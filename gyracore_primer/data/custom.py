# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""
gyracore_primer/data/custom.py — a custom organism from the user's files.

An organism that is not in NCBI RefSeq (or that has a different annotation:
Ensembl, GENCODE, FlyBase, WormBase, a genome assembly of your own) can be added
from files:

  A. GENOME + ANNOTATION — the genome (FASTA) and the annotation (GTF or GFF3).
     For every transcript the program assembles the sequence from the exons (the
     − strand reversed and complemented), stores the positions of the exon-exon
     junctions in transcript coordinates, the Gene ID / symbol from the
     attributes (gene_id, gene_name, Name, gene, Dbxref GeneID), the type
     (coding when it has a CDS or the biotype protein_coding; NMD from the
     biotype) and the main-variant markers (MANE Select, Ensembl canonical,
     RefSeq Select).
     Genes without exons (prokaryotic annotations: gene → CDS) get their
     sequence from the CDS (or from the gene itself) — as an intronless
     transcript.
  B. TRANSCRIPTOME — a FASTA of transcripts (e.g. Ensembl cDNA, Trinity, a set
     of your own). The gene is read from the header (gene:..., gene_symbol:...,
     gene=..., Trinity ..._g1_i1 → ..._g1); without exon boundaries (no gDNA
     protection — the −RT control is mandatory).

The result is the same index as for RefSeq (refseq_rna.sqlite) and a FASTA of
transcripts for the RNA BLAST database; the genome (if there is one) — for the
genomic BLAST database. That way design, BLAST and the reports work exactly as
they do for organisms from NCBI.
"""

import gzip
import io
import json
import os
import re
import sqlite3
import time
import zlib
from typing import Dict, List, Tuple

from gyracore_primer.data import datasets
from gyracore_primer.data.datasets import CancelledError, INDEX_NAME, SCHEMA, INDEXES, Progress, _flush, _say

RNA_FASTA = "transcripts_rna.fna"          # nazwa pasuje do wzorca scan_folder (rna.fna)
_COMP = str.maketrans("ACGTRYKMBDHVNacgtrykmbdhvn", "TGCAYRMKVHDBNtgcayrmkvhdbn")


def revcomp(s: str) -> str:
    return s.translate(_COMP)[::-1]


def _open(path: str):
    if path.lower().endswith(".gz"):
        return io.TextIOWrapper(gzip.open(path, "rb"), encoding="utf-8", errors="replace")
    return open(path, encoding="utf-8", errors="replace")


def _clean_id(s: str) -> str:
    """An identifier safe for makeblastdb -parse_seqids (no spaces and no "|", up
    to 48 characters)."""
    s = re.sub(r"[\s|,;]+", "_", (s or "").strip()) or "tx"
    if len(s) > 48:
        import hashlib
        s = s[:39] + "_" + hashlib.md5(s.encode()).hexdigest()[:8]
    return s


def _short_id(s: str) -> str:
    """Without prefixes such as "transcript:", "gene:", "rna-", "gene-" (Ensembl,
    RefSeq GFF3)."""
    return re.sub(r"^(transcript|gene|rna|mrna|cds|exon|id)[:-]", "", s or "", flags=re.I)


# ══════════════════════════════════════════════════════════════════════════════
#  ADNOTACJA: GTF / GFF3
# ══════════════════════════════════════════════════════════════════════════════
_GTF_ATTR = re.compile(r'\s*([A-Za-z0-9_.\-]+)\s+(?:"([^"]*)"|([^;\s]+))\s*;?')


def _attrs_gtf(col: str) -> Dict[str, object]:
    out: Dict[str, object] = {}
    for m in _GTF_ATTR.finditer(col):
        k, v = m.group(1), m.group(2) if m.group(2) is not None else m.group(3)
        v = _one_line(v)
        if k == "tag":
            out.setdefault("tag", []).append(v)
        elif k not in out:
            out[k] = v
    return out


def _one_line(v: str) -> str:
    """An attribute value as one line of text.

    GFF3 encodes special characters percent-wise, so `%0A` in an attribute is a
    real newline once decoded. Such a value then goes into a FASTA title, where
    a newline means "end of the description" — a file from someone else's
    annotation could add records to the BLAST database that the annotation does
    not hold. So we turn control characters into spaces as soon as the
    attributes are read.
    """
    return re.sub(r"\s+", " ", re.sub(r"[\x00-\x1f\x7f]", " ", v)).strip()


def _attrs_gff3(col: str) -> Dict[str, object]:
    from urllib.parse import unquote
    out: Dict[str, object] = {}
    for part in col.strip().split(";"):
        if "=" not in part:
            continue
        k, v = part.split("=", 1)
        k = k.strip()
        if k == "tag":
            out["tag"] = [_one_line(unquote(x)) for x in v.split(",")]
        else:
            out[k] = _one_line(unquote(v))
    return out


def detect_format(path: str) -> str:
    """'gtf' albo 'gff3' (po pierwszych liniach z cechami)."""
    with _open(path) as fh:
        for i, line in enumerate(fh):
            if line.startswith("##gff-version 3"):
                return "gff3"
            if line.startswith("#") or not line.strip():
                continue
            cols = line.rstrip("\n").split("\t")
            if len(cols) >= 9:
                a = cols[8]
                if re.search(r'\b(gene_id|transcript_id)\s+"', a):
                    return "gtf"
                if "=" in a:
                    return "gff3"
            if i > 2000:
                break
    raise ValueError("Nie rozpoznano formatu adnotacji (oczekiwany GTF albo GFF3, "
                     "9 kolumn rozdzielonych tabulatorem)")


_TX_TYPES = {"mrna", "transcript", "ncrna", "lnc_rna", "lncrna", "rrna", "trna", "snrna",
             "snorna", "mirna", "primary_transcript", "pseudogenic_transcript", "misc_rna",
             "antisense_rna", "nmd_transcript_variant", "unconfirmed_transcript",
             "processed_transcript", "c_gene_segment", "v_gene_segment", "scrna", "tmrna",
             "srp_rna", "rnase_p_rna", "rnase_mrp_rna", "telomerase_rna", "y_rna",
             "vault_rna", "guide_rna", "pirna", "sirna"}
_GENE_TYPES = {"gene", "ncrna_gene", "pseudogene", "protein_coding_gene"}


def _first(a: dict, *keys) -> str:
    for k in keys:
        v = a.get(k)
        if v:
            return str(v)
    return ""


def _gene_id_from(a: dict) -> str:
    m = re.search(r"GeneID:(\d+)", str(a.get("Dbxref", "")))
    return m.group(1) if m else ""


def parse_annotation(path: str, cb: Progress = None, cancel=None) -> Tuple[Dict[str, dict], str]:
    """The transcripts from an annotation: {tid: {seqid, strand, exons[(s,e)],
    cds[(s,e)], gene_id, symbol, biotype, tags, name, desc}} (coordinates
    1-based, inclusive). Returns (transcripts, format)."""
    fmt = detect_format(path)
    parse = _attrs_gtf if fmt == "gtf" else _attrs_gff3
    tx: Dict[str, dict] = {}
    genes: Dict[str, dict] = {}            # GFF3: ID genu -> atrybuty
    tx_parent: Dict[str, str] = {}         # GFF3: ID transkryptu -> ID genu
    gene_segs: Dict[str, dict] = {}        # genes without transcripts (prokaryotes)
    n = 0
    t0 = time.time()

    def T(tid, seqid, strand):
        t = tx.get(tid)
        if t is None:
            t = tx[tid] = {"seqid": seqid, "strand": strand, "exons": [], "cds": [],
                           "gene_id": "", "symbol": "", "biotype": "", "tags": set(),
                           "name": "", "desc": "", "version": "", "gene_key": ""}
        return t

    with _open(path) as fh:
        for line in fh:
            if line.startswith("#"):
                if line.startswith("##FASTA"):
                    break                      # GFF3 with the sequences attached
                continue
            n += 1
            if n % 200000 == 0:
                if cancel is not None and cancel.is_set():
                    raise CancelledError("przerwano odczyt adnotacji")
                _say(cb, f"Adnotacja: {n:,} linii ({time.time() - t0:.0f} s)".replace(",", " "),
                     None)
            cols = line.rstrip("\n").split("\t")
            if len(cols) < 9:
                continue
            seqid, ftype, s, e, strand = cols[0], cols[2], cols[3], cols[4], cols[6]
            try:
                s, e = int(s), int(e)
            except ValueError:
                continue
            ft = ftype.lower()
            a = parse(cols[8])
            if fmt == "gtf":
                tid = _first(a, "transcript_id")
                if ft == "gene" or not tid:
                    continue
                if ft not in ("exon", "cds", "transcript", "mrna"):
                    continue
                t = T(tid, seqid, strand)
                if t["seqid"] != seqid:        # ten sam ID na innej sekwencji (np. PAR chrY)
                    continue
                if ft == "exon":
                    t["exons"].append((s, e))
                elif ft == "cds":
                    t["cds"].append((s, e))
                t["gene_id"] = t["gene_id"] or _first(a, "gene_id")
                t["symbol"] = t["symbol"] or _first(a, "gene_name", "gene_symbol", "gene")
                t["biotype"] = t["biotype"] or _first(a, "transcript_biotype", "transcript_type",
                                                      "gene_biotype", "gene_type")
                t["name"] = t["name"] or _first(a, "transcript_name")
                t["version"] = t["version"] or _first(a, "transcript_version")
                t["tags"].update(a.get("tag") or [])
                continue
            # ── GFF3 ──
            fid = _first(a, "ID")
            parents = [p for p in str(a.get("Parent", "")).split(",") if p]
            if ft in _GENE_TYPES:
                if fid:
                    genes[fid] = a
                    gene_segs.setdefault(fid, {"seqid": seqid, "strand": strand,
                                               "span": (s, e), "cds": []})
                continue
            if ft in _TX_TYPES or (fid and parents and ft not in ("exon", "cds", "five_prime_utr",
                                                                  "three_prime_utr", "intron",
                                                                  "start_codon", "stop_codon")
                                   and ft.endswith(("rna", "transcript"))):
                if fid:
                    t = T(fid, seqid, strand)
                    tx_parent[fid] = parents[0] if parents else ""
                    t["gene_key"] = tx_parent[fid]
                    t["name"] = t["name"] or _first(a, "transcript_id", "Name")
                    t["biotype"] = t["biotype"] or _first(a, "biotype", "transcript_biotype",
                                                          "gbkey") or ftype
                    if ft == "mrna" and not t["biotype"]:
                        t["biotype"] = "protein_coding"
                    t["symbol"] = t["symbol"] or _first(a, "gene", "gene_name")
                    t["gene_id"] = t["gene_id"] or _gene_id_from(a)
                    t["desc"] = t["desc"] or _first(a, "product", "description")
                    t["version"] = t["version"] or _first(a, "version")
                    t["tags"].update(a.get("tag") or [])
                    t["ftype"] = ft
                continue
            if ft in ("exon", "cds"):
                for p in parents:
                    if ft == "cds" and p in gene_segs and p not in tx:
                        gene_segs[p]["cds"].append((s, e))      # gen → CDS (prokarioty)
                        gene_segs[p].setdefault("cds_attrs", a)
                        continue
                    t = T(p, seqid, strand)
                    if t["seqid"] != seqid:
                        continue
                    (t["exons"] if ft == "exon" else t["cds"]).append((s, e))
                    t["symbol"] = t["symbol"] or _first(a, "gene", "gene_name")
                    t["gene_id"] = t["gene_id"] or _gene_id_from(a)
                    if ft == "cds" and not t["desc"]:
                        t["desc"] = _first(a, "product")
    if fmt == "gff3":
        # the transcripts take the gene's data (symbol, Gene ID, description)
        for tid, t in tx.items():
            g = genes.get(t.get("gene_key") or tx_parent.get(tid, "")) or genes.get(tid) or {}
            t["symbol"] = t["symbol"] or _first(g, "Name", "gene_name", "gene", "locus_tag")
            t["gene_id"] = (t["gene_id"] or _gene_id_from(g) or _first(g, "gene_id")
                            or _short_id(t.get("gene_key") or ""))
            if not t["desc"]:
                t["desc"] = _first(g, "description", "product")
            if not t["biotype"] or t["biotype"] in ("mrna", "transcript"):
                t["biotype"] = _first(g, "biotype", "gene_biotype") or t["biotype"]
        # genes without transcripts — the sequence from the CDS or from the whole gene
        # (no introns)
        with_tx = set(tx_parent.values())
        for gid, g in gene_segs.items():
            if gid in with_tx or gid in tx:
                continue
            ga = genes.get(gid) or {}
            gb = _first(ga, "gene_biotype", "biotype")
            if not g["cds"] and gb not in ("protein_coding", ""):
                continue
            if not g["cds"] and _first(ga, "pseudo") == "true":
                continue
            segs = sorted(g["cds"]) or [g["span"]]
            # the CDS segments of an intronless gene joined into one stretch (frame
            # shifts / programmed ribosomal slippage give overlapping segments)
            span = (min(x for x, _ in segs), max(y for _, y in segs))
            ca = g.get("cds_attrs") or {}
            tid = gid
            t = T(tid, g["seqid"], g["strand"])
            t["exons"] = [span]
            t["cds"] = list(g["cds"])
            t["symbol"] = _first(ga, "Name", "gene", "locus_tag") or _short_id(gid)
            t["gene_id"] = _gene_id_from(ga) or _first(ga, "locus_tag") or _short_id(gid)
            t["biotype"] = "protein_coding" if g["cds"] else (gb or "gene")
            t["desc"] = _first(ca, "product") or _first(ga, "description", "product")
            t["name"] = _first(ca, "protein_id", "Name") or ""
            t["intronless_gene"] = True
    # transcripts without exons: the CDS as exons (some GFF3 / GTF annotations have
    # no "exon")
    out = {}
    for tid, t in tx.items():
        if not t["exons"] and t["cds"]:
            t["exons"] = list(t["cds"])
        if not t["exons"]:
            continue
        out[tid] = t
    return out, fmt


# ══════════════════════════════════════════════════════════════════════════════
#  GENOM (FASTA) — strumieniowo, chromosom po chromosomie
# ══════════════════════════════════════════════════════════════════════════════
def iter_fasta(path: str):
    """(id, sequence) of the successive FASTA records (id = the first word of the
    header)."""
    name, desc, buf = None, "", []
    with _open(path) as fh:
        for line in fh:
            if line.startswith(">"):
                if name is not None:
                    yield name, desc, "".join(buf)
                head = line[1:].strip()
                name = head.split()[0] if head else ""
                desc = head[len(name):].strip()
                buf = []
            elif name is not None:
                buf.append(line.strip())
    if name is not None:
        yield name, desc, "".join(buf)


def _seq_aliases(seqid: str) -> List[str]:
    """The names of the same sequence in different conventions (chr1 ↔ 1,
    chrM ↔ MT)."""
    out = [seqid]
    if seqid.lower().startswith("chr"):
        out.append(seqid[3:])
    else:
        out.append("chr" + seqid)
    if seqid in ("MT", "chrMT"):
        out.append("chrM")
    if seqid in ("chrM", "M"):
        out.append("MT")
    return out


def _splice(chrom: str, t: dict) -> Tuple[str, List[List[int]]]:
    """The transcript sequence 5′→3′ and the exons [start, end) in its own
    coordinates."""
    ex = sorted(set(t["exons"]))
    # overlapping exons (an annotation error) — merged
    merged: List[List[int]] = []
    for s, e in ex:
        if merged and s <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])
    parts = [chrom[s - 1:e] for s, e in merged]
    if t["strand"] == "-":
        parts = [revcomp(p) for p in reversed(parts)]
    seq = "".join(parts).upper()
    coords, pos = [], 0
    for p in parts:
        coords.append([pos, pos + len(p)])
        pos += len(p)
    return seq, coords


def _merged_exons(t: dict) -> List[List[int]]:
    """The genomic exons (1-based, inclusive) merged and in ascending order — as
    in _splice."""
    merged: List[List[int]] = []
    for s_, e_ in sorted(set(t.get("exons") or ())):
        if merged and s_ <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], e_)
        else:
            merged.append([s_, e_])
    return merged


def cds_in_tx(t: dict, tx_len: int) -> str:
    """The CDS from the annotation (genome coordinates) → "start-end" in the
    transcript (0-based, half-open; the suffix "p" = a length not divisible by
    3). "" when the annotation has no CDS or the exons do not match the
    transcript length."""
    cds = sorted(set(t.get("cds") or ()))
    merged = _merged_exons(t)
    if not cds or not merged or sum(e - s + 1 for s, e in merged) != tx_len:
        return ""

    def pos(p: int):
        off = 0
        for s_, e_ in merged:
            if s_ <= p <= e_:
                q = off + (p - s_)
                return tx_len - 1 - q if t.get("strand") == "-" else q
            off += e_ - s_ + 1
        return None

    a, b = pos(cds[0][0]), pos(cds[-1][1])
    if a is None or b is None:
        return ""
    lo, hi = (a, b) if a <= b else (b, a)
    if hi + 1 - lo < 6 or hi + 1 > tx_len:
        return ""
    return f"{lo}-{hi + 1}" + ("" if (hi + 1 - lo) % 3 == 0 else "p")


def _keywords(tags) -> str:
    low = {str(x).lower().replace("_", " ") for x in tags or ()}
    kw = []
    if any("mane select" in x for x in low):
        kw.append("MANE Select")
    if any("refseq select" in x for x in low):
        kw.append("RefSeq Select")
    if any("canonical" in x for x in low):
        kw.append("Ensembl canonical")
    return "; ".join(kw)


_CODING = {"protein_coding", "mrna", "nonsense_mediated_decay", "non_stop_decay",
           "protein_coding_lof", "ig_c_gene", "ig_v_gene", "tr_c_gene", "tr_v_gene"}


def _row(acc: str, t: dict, seq: str, exons: list) -> dict:
    bt = (t.get("biotype") or "").lower()
    coding = bool(t.get("cds")) or bt in _CODING
    sym = t.get("symbol") or t.get("gene_id") or acc
    desc_parts = [sym]
    if t.get("desc"):
        desc_parts.append(t["desc"])
    if t.get("name") and t["name"] != sym and t["name"] != acc:
        desc_parts.append(t["name"])
    if bt:
        desc_parts.append(bt.replace("_", " ").replace("nonsense mediated decay",
                                                       "nonsense-mediated decay"))
    return {"acc": acc, "acc_nov": re.sub(r"\.\d+$", "", acc),
            "gene_id": str(t.get("gene_id") or sym), "symbol": sym, "synonyms": "",
            "description": ", ".join(desc_parts), "keywords": _keywords(t.get("tags")),
            "is_coding": 1 if coding else 0, "exons": json.dumps(exons), "length": len(seq),
            "seq": zlib.compress(seq.encode("ascii", "replace")),
            "cds": cds_in_tx(t, len(seq))}


def _fasta_title(r: dict) -> str:
    # the symbol in the last brackets — that is how the BLAST check reads it (like
    # RefSeq titles).
    # The title has to be one line (see `_one_line`), even when the description came
    # from somewhere other than the annotation attributes.
    return _one_line(f"{r['description']} ({r['symbol']})")


def _new_index(out_path: str):
    tmp = out_path + ".building"
    if os.path.exists(tmp):
        os.remove(tmp)
    con = sqlite3.connect(tmp)
    con.executescript(SCHEMA)
    return con, tmp


def _finish_index(con, tmp, out_path, n, meta: dict):
    con.executescript(INDEXES)
    rows = [("built", time.strftime("%Y-%m-%d %H:%M")), ("records", str(n))]
    rows += [(k, str(v)) for k, v in meta.items()]
    con.executemany("INSERT OR REPLACE INTO meta VALUES (?,?)", rows)
    con.commit()
    con.close()
    os.replace(tmp, out_path)


def build_from_genome(genome: str, annotation: str, folder: str, organism: str,
                      cb: Progress = None, cancel=None) -> dict:
    """The index + a FASTA of transcripts from a genome and an annotation. Returns
    a summary."""
    os.makedirs(folder, exist_ok=True)
    _say(cb, "Czytam adnotację …", None)
    tx, fmt = parse_annotation(annotation, cb, cancel)
    if not tx:
        raise ValueError("W adnotacji nie znaleziono transkryptów z egzonami "
                         "(cechy exon/CDS z transcript_id albo Parent)")
    by_seq: Dict[str, List[str]] = {}
    for tid, t in tx.items():
        by_seq.setdefault(t["seqid"], []).append(tid)
    alias = {}
    for sid in by_seq:
        for a in _seq_aliases(sid):
            alias.setdefault(a, sid)
    out_path = os.path.join(folder, INDEX_NAME)
    fa_path = os.path.join(folder, RNA_FASTA)
    con, tmp = _new_index(out_path)
    n, multi, done_seqs, batch = 0, 0, set(), []
    t0 = time.time()
    with open(fa_path + ".part", "w", encoding="ascii", errors="replace") as fa:
        for name, _desc, chrom in iter_fasta(genome):
            if cancel is not None and cancel.is_set():
                con.close()
                os.remove(tmp)
                raise CancelledError("przerwano budowę indeksu")
            sid = alias.get(name)
            if sid is None or sid in done_seqs:
                continue
            done_seqs.add(sid)
            for tid in by_seq[sid]:
                t = tx[tid]
                seq, exons = _splice(chrom, t)
                if len(seq) < 20 or set(seq) <= {"N"}:
                    continue
                acc = tid
                v = t.get("version")
                if v and not re.search(r"\.\d+$", acc):
                    acc = f"{acc}.{v}"
                acc = _clean_id(_short_id(acc))
                r = _row(acc, t, seq, exons)
                multi += len(exons) > 1
                batch.append(r)
                fa.write(f">{acc} {_fasta_title(r)}\n")
                for i in range(0, len(seq), 80):
                    fa.write(seq[i:i + 80] + "\n")
                n += 1
                if len(batch) >= 2000:
                    _flush(con, batch)
                    batch = []
            _say(cb, f"Transkrypty z genomu: {n:,} ({name}, {time.time() - t0:.0f} s)"
                 .replace(",", " "), None)
    _flush(con, batch)
    missing = sorted(set(by_seq) - done_seqs)
    if n == 0:
        con.close()
        os.remove(tmp)
        os.remove(fa_path + ".part")
        raise ValueError("Nazwy sekwencji w adnotacji nie pasują do nagłówków genomu FASTA "
                         f"(np. adnotacja: {', '.join(list(by_seq)[:3])}). Sprawdź, czy pliki "
                         "pochodzą z tego samego złożenia genomu.")
    os.replace(fa_path + ".part", fa_path)
    _finish_index(con, tmp, out_path, n, {
        "organism": organism, "source": "custom-genome", "format": fmt, "with_exons": n,
        "sources": json.dumps([os.path.basename(genome), os.path.basename(annotation)]),
        "multi_exon": multi, "missing_seqs": len(missing)})
    _say(cb, f"Indeks gotowy: {n:,} transkryptów".replace(",", " "), 1.0)
    return {"transcripts": n, "multi_exon": multi, "missing_seqs": missing[:20],
            "format": fmt, "index": out_path, "rna_fasta": fa_path}


# ── transkryptom FASTA ────────────────────────────────────────────────────────
_HDR_GENE = [re.compile(r"\bgene_symbol[:=](\S+)"), re.compile(r"\bgene_name[:=](\S+)"),
             re.compile(r"\bgene=(\S+)"), re.compile(r"\bgene:(\S+)"),
             re.compile(r"\bGN=(\S+)")]
_HDR_GID = [re.compile(r"\bgene:(\S+)"), re.compile(r"\bgene_id[:=](\S+)"),
            re.compile(r"\bGeneID[:=](\d+)")]


def parse_tx_header(tid: str, desc: str) -> Tuple[str, str, str, str]:
    """(gene_id, symbol, biotype, description) from a transcript FASTA header."""
    sym = next((m.group(1) for p in _HDR_GENE for m in [p.search(desc)] if m), "")
    gid = next((m.group(1) for p in _HDR_GID for m in [p.search(desc)] if m), "")
    bt = ""
    m = re.search(r"\btranscript_biotype[:=](\S+)", desc)
    if m:
        bt = m.group(1)
    m = re.search(r"\bdescription:(.*?)(?:\s+\[Source:|$)", desc)
    d = m.group(1).strip() if m else ""
    if not gid:
        m = re.match(r"^(.+_c\d+_g\d+)_i\d+$", tid)            # Trinity
        if m:
            gid = m.group(1)
    if not gid:
        gid = sym or tid
    gid = re.sub(r"\.\d+$", "", gid) if gid.upper().startswith("ENS") else gid
    if not d:
        d = re.sub(r"\b\w+[:=]\S+", "", desc).strip()
    return gid, sym or gid, bt, d


def build_from_transcripts(fasta: str, folder: str, organism: str, cb: Progress = None,
                           cancel=None) -> dict:
    os.makedirs(folder, exist_ok=True)
    out_path = os.path.join(folder, INDEX_NAME)
    fa_path = os.path.join(folder, RNA_FASTA)
    con, tmp = _new_index(out_path)
    n, batch, seen = 0, [], set()
    t0 = time.time()
    with open(fa_path + ".part", "w", encoding="ascii", errors="replace") as fa:
        for tid, desc, seq in iter_fasta(fasta):
            if cancel is not None and cancel.is_set():
                con.close()
                os.remove(tmp)
                raise CancelledError("przerwano budowę indeksu")
            seq = re.sub(r"[^A-Za-z]", "", seq).upper().replace("U", "T")
            if len(seq) < 20:
                continue
            acc = _clean_id(tid)
            if acc in seen:
                continue
            seen.add(acc)
            gid, sym, bt, d = parse_tx_header(tid, desc)
            t = {"gene_id": gid, "symbol": sym, "biotype": bt, "desc": d, "tags": (),
                 "cds": [], "name": ""}
            r = _row(acc, t, seq, [[0, len(seq)]])
            if not bt:
                r["is_coding"] = 1
            batch.append(r)
            fa.write(f">{acc} {_fasta_title(r)}\n")
            for i in range(0, len(seq), 80):
                fa.write(seq[i:i + 80] + "\n")
            n += 1
            if len(batch) >= 2000:
                _flush(con, batch)
                batch = []
                _say(cb, f"Transkrypty: {n:,} ({time.time() - t0:.0f} s)".replace(",", " "),
                     None)
    _flush(con, batch)
    if n == 0:
        con.close()
        os.remove(tmp)
        os.remove(fa_path + ".part")
        raise ValueError("Plik nie zawiera sekwencji FASTA (≥ 20 nt)")
    os.replace(fa_path + ".part", fa_path)
    _finish_index(con, tmp, out_path, n, {
        "organism": organism, "source": "custom-transcriptome", "with_exons": n,
        "sources": json.dumps([os.path.basename(fasta)]), "multi_exon": 0})
    _say(cb, f"Indeks gotowy: {n:,} transkryptów".replace(",", " "), 1.0)
    return {"transcripts": n, "multi_exon": 0, "index": out_path, "rna_fasta": fa_path}


# ══════════════════════════════════════════════════════════════════════════════
#  PROFIL I PRZYGOTOWANIE DANYCH
# ══════════════════════════════════════════════════════════════════════════════
def make_profile(name: str, kind: str, files: Dict[str, str], taxid: int = 0,
                 assembly_name: str = "", intronless: bool = False,
                 keep_copy: bool = True) -> dict:
    """The profile of a custom organism (the same shape as a profile from
    data/organisms.py)."""
    name = re.sub(r"\s+", " ", (name or "").strip())
    if not name:
        raise ValueError("Podaj nazwę organizmu")
    asm = (assembly_name or "").strip() or ("transcriptome" if kind == "transcriptome"
                                            else "custom")
    from gyracore_primer.data import organisms
    species = organisms.species_slug(name)
    slug = f"{species}/custom_" + (re.sub(r"[^A-Za-z0-9._-]+", "_", asm).strip("_") or "v")
    base = re.sub(r"[^A-Za-z0-9._-]+", "_", f"{name}_{asm}").strip("_")
    src = ", ".join(os.path.basename(v) for v in files.values() if v)
    return {"name": name, "taxid": int(taxid or 0), "common": "", "assembly": "",
            "assembly_name": asm, "slug": slug, "source": "custom", "kind": kind,
            "species": species, "release": asm, "keep_copy": bool(keep_copy),
            "files": {k: v for k, v in files.items() if v}, "intronless": bool(intronless),
            "urls": {}, "rna_db": f"{base}_rna", "genome_db": f"{base}_genomic",
            "annotation": "własne pliki: " + src,
            "select": "custom"}


def usable_files(org: dict, folder: str = "") -> Dict[str, str]:
    """The source files to use: the original and, when it is gone, the copy in the
    program's folder (<version folder>/sources)."""
    out = {}
    for k, v in (org.get("files") or {}).items():
        if v and os.path.isfile(v):
            out[k] = v
        elif v and folder:
            cp = os.path.join(folder, "sources", os.path.basename(v))
            if os.path.isfile(cp):
                out[k] = cp
    return out


def check_files(org: dict, folder: str = "") -> List[str]:
    """The profile's missing files (empty = everything is in place; a copy in the
    program's folder counts too)."""
    f = org.get("files") or {}
    ok = usable_files(org, folder)
    need = ["transcripts"] if org.get("kind") == "transcriptome" else ["genome", "annotation"]
    return [f.get(k) or k for k in need if k not in ok]


def copy_sources(org: dict, folder: str, cb: Progress = None, cancel=None) -> None:
    """A copy of the source files in the program's folder — the annotation always
    (it is small), the genome / transcriptome when the user left "Keep a copy of
    the files" ticked."""
    dest = os.path.join(folder, "sources")
    keep = bool(org.get("keep_copy", True))
    for k, v in (org.get("files") or {}).items():
        if not v or not os.path.isfile(v) or (k != "annotation" and not keep):
            continue
        cp = os.path.join(dest, os.path.basename(v))
        if os.path.isfile(cp) and os.path.getsize(cp) == os.path.getsize(v):
            continue
        os.makedirs(dest, exist_ok=True)
        total = os.path.getsize(v) or 1
        done = 0
        with open(v, "rb") as src, open(cp + ".part", "wb") as dst:
            while True:
                if cancel is not None and cancel.is_set():
                    dst.close()
                    os.remove(cp + ".part")
                    raise CancelledError("przerwano kopiowanie")
                b = src.read(1 << 22)
                if not b:
                    break
                dst.write(b)
                done += len(b)
                _say(cb, f"Kopiuję {os.path.basename(v)}", done / total)
        os.replace(cp + ".part", cp)


def prepare(folder: str, org: dict, want_genome: bool, cb: Progress = None,
            cancel=None) -> dict:
    """The index, the RNA BLAST database and (optionally) the genomic one of a
    custom organism."""
    os.makedirs(folder, exist_ok=True)
    files = usable_files(org, folder)
    label = f"{org['name']} {org.get('assembly_name', '')}".strip()
    g_steps = [("baza BLAST genomowa", 120)] if want_genome and files.get("genome") else []
    st = datasets.Stages(cb, [("kopia plików źródłowych", 15),
                             ("indeks transkryptów z plików", 60), ("baza BLAST RNA", 40)]
                        + g_steps + [("metryczka danych (SHA-256)", 10)])
    copy_sources(org, folder, st.start(0), cancel)
    files = usable_files(org, folder)
    cb = st.start(1)
    f = datasets.scan_folder(folder)
    if not f["index"] or not os.path.isfile(os.path.join(folder, RNA_FASTA)):
        miss = check_files(org, folder)
        if miss:
            raise FileNotFoundError("Brak pliku: " + ", ".join(miss))
        if org.get("kind") == "transcriptome":
            build_from_transcripts(files["transcripts"], folder, org["name"], cb, cancel)
        else:
            build_from_genome(files["genome"], files["annotation"], folder, org["name"],
                              cb, cancel)
        for old in datasets._db_files(datasets.blast_db_path(folder, org)):
            try:
                os.remove(old)                 # nowa adnotacja -> nowa baza RNA
            except OSError:
                pass
    cb = st.start(2)
    f = datasets.scan_folder(folder)
    if not f["rna_db"]:
        datasets.build_blast_db(os.path.join(folder, RNA_FASTA),
                               datasets.blast_db_path(folder, org),
                               f"Transcripts {label} (GyraCore)", cb, cancel)
    if g_steps:
        cb = st.start(3)
    f = datasets.scan_folder(folder)
    if want_genome and not f["genome_db"] and files.get("genome"):
        if not os.path.isfile(files["genome"]):
            raise FileNotFoundError("Brak pliku genomu: " + files["genome"])
        datasets.build_blast_db(files["genome"], datasets.blast_db_path(folder, org, True),
                               f"{label} genomic (GyraCore)", cb, cancel)
    from gyracore_primer.data import provenance
    provenance.record(folder, org, st.start(len(g_steps) + 3))
    st.done()
    return datasets.scan_folder(folder)


def blast_only(folder: str, org: dict, genome: bool, cb: Progress = None, cancel=None) -> dict:
    if not genome:
        return prepare(folder, org, False, cb, cancel)
    g = usable_files(org, folder).get("genome")
    if not g or not os.path.isfile(g):
        raise FileNotFoundError("Ten organizm nie ma pliku genomu (FASTA)")
    datasets.build_blast_db(g, datasets.blast_db_path(folder, org, True),
                           f"{org['name']} {org.get('assembly_name', '')} genomic (GyraCore)",
                           cb, cancel)
    from gyracore_primer.data import provenance
    provenance.record(folder, org)
    return datasets.scan_folder(folder)
