# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""
gyracore_primer/data/ensembl.py — the Ensembl and Ensembl Genomes data source.

Organisms from Ensembl (vertebrates: ftp.ensembl.org) and Ensembl Genomes
(plants, invertebrates, fungi, protists: ftp.ensemblgenomes.ebi.ac.uk). Every
Ensembl release has a permanent directory (release-116, plants/release-63 ...),
so several data versions can sit side by side, like the RefSeq releases.

The data of a version:
  * transcripts: <Species>.<assembly>.cdna.all.fa.gz + .ncrna.fa.gz — ready,
    assembled transcript sequences (no assembling from the genome),
  * annotation: <Species>.<assembly>.<release>.gtf.gz — the exon structure (the
    exon lengths in 5′→3′ order = the junctions in transcript coordinates), the
    gene, the biotype, the MANE Select / Ensembl canonical markers,
  * the genome (optional, for the gDNA test): dna.primary_assembly (or
    toplevel).

The result is the same index and the same BLAST databases as for RefSeq and for
custom organisms. Bacteria from Ensembl Bacteria are not supported (thousands of
strains in collections) — for bacteria there is NCBI RefSeq.
"""

import json
import os
import re
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from typing import Callable, List, Optional

REST = "https://rest.ensembl.org"
FTP_MAIN = "https://ftp.ensembl.org/pub"
FTP_EG = "https://ftp.ensemblgenomes.ebi.ac.uk/pub"
UA = {"User-Agent": "GyraCore-PrimerDesign"}
DIVISIONS = {"EnsemblVertebrates": ("", "Ensembl"), "EnsemblPlants": ("plants", "Ensembl Plants"),
             "EnsemblMetazoa": ("metazoa", "Ensembl Metazoa"),
             "EnsemblFungi": ("fungi", "Ensembl Fungi"),
             "EnsemblProtists": ("protists", "Ensembl Protists")}
N_RELEASES = 6                     # how many of the latest releases to show


def _json(url: str, timeout: float = 30.0):
    rq = urllib.request.Request(url, headers=dict(UA, Accept="application/json"))
    with urllib.request.urlopen(rq, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def _text(url: str, timeout: float = 60.0) -> str:
    rq = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(rq, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def _listing(url: str) -> List[str]:
    try:
        html = _text(url, 30)
    except Exception:                                        # noqa: BLE001
        return []
    return [h for h in re.findall(r'href="([^"?/][^"]*)"', html) if not h.startswith("http")]


def latest_release(division: str) -> int:
    if division == "EnsemblVertebrates":
        return int(_json(f"{REST}/info/data?content-type=application/json")["releases"][0])
    return int(_json(f"{REST}/info/eg_version?content-type=application/json")["version"])


def find_genome(query: str) -> dict:
    """The reference genome of a species in Ensembl (the Latin name, the Ensembl
    name or a taxid) — the /info/genomes entry (name, division, assembly,
    taxid)."""
    q = (query or "").strip()
    if not q:
        raise ValueError("Podaj nazwę organizmu albo taxid")
    target = re.sub(r"[^a-z0-9]+", "_", q.lower()).strip("_")
    try:
        lst = _json(f"{REST}/info/genomes/taxonomy/{urllib.parse.quote(q)}"
                    "?content-type=application/json")
    except Exception:                                        # noqa: BLE001
        lst = []
    if isinstance(lst, dict):
        lst = [lst]
    if not lst:
        try:
            lst = [_json(f"{REST}/info/genomes/{urllib.parse.quote(target)}"
                         "?content-type=application/json")]
        except Exception:                                    # noqa: BLE001
            lst = []
    lst = [g for g in lst if g.get("division") in DIVISIONS]
    if not lst:
        raise ValueError(f"Nie znaleziono „{q}” w Ensembl ani Ensembl Genomes (rośliny, "
                         "bezkręgowce, grzyby, pierwotniaki). Bakterie — przez NCBI RefSeq.")
    # the reference species: the exact name, without a strain; Ensembl proper before
    # Genomes
    def score(g):
        return (g.get("name") != target, bool(g.get("strain")) and g.get("name") != target,
                g.get("taxonomy_id") != g.get("species_taxonomy_id"),
                g.get("division") != "EnsemblVertebrates", len(g.get("name", "")))
    return sorted(lst, key=score)[0]


def _species_dir(base: str, name: str, division: str, rel: int) -> Optional[str]:
    """The species directory in fasta/ (plain or inside an Ensembl Genomes
    collection)."""
    if _listing(f"{base}/fasta/{name}/cdna/"):
        return name
    if division == "EnsemblVertebrates":
        return None
    try:
        txt = _text(f"{base}/species_{division}.txt", 120)
    except Exception:                                        # noqa: BLE001
        return None
    for line in txt.splitlines():
        c = line.split("\t")
        if len(c) > 13 and c[1] == name:
            m = re.match(r"(.+_collection)_core_", c[13])
            if m:
                return f"{m.group(1)}/{name}"
    return None


def _release_profile(g: dict, rel: int) -> Optional[dict]:
    """The organism profile for an Ensembl release (the file addresses), or None
    when the species is not in that release."""
    from gyracore_primer.data import organisms
    division = g["division"]
    sub, label = DIVISIONS[division]
    base = (f"{FTP_MAIN}/release-{rel}" if not sub else f"{FTP_EG}/{sub}/release-{rel}")
    sdir = _species_dir(base, g["name"], division, rel)
    if not sdir:
        return None
    cdna = [h for h in _listing(f"{base}/fasta/{sdir}/cdna/") if h.endswith(".cdna.all.fa.gz")]
    if not cdna:
        return None
    ncrna = [h for h in _listing(f"{base}/fasta/{sdir}/ncrna/") if h.endswith(".ncrna.fa.gz")]
    gtfs = [h for h in _listing(f"{base}/gtf/{sdir}/") if re.search(r"\.\d+\.gtf\.gz$", h)
            and ".chr." not in h and "abinitio" not in h]
    dna = _listing(f"{base}/fasta/{sdir}/dna/")
    genome = next((h for h in dna if h.endswith(".dna.primary_assembly.fa.gz")), None) or \
        next((h for h in dna if h.endswith(".dna.toplevel.fa.gz")), None)
    if not gtfs:
        return None
    m = re.match(r"^([^.]+)\.(.+)\.cdna\.all\.fa\.gz$", cdna[0])
    asm = m.group(2) if m else g.get("assembly_default", "")
    name = (g.get("scientific_name") or g["name"].replace("_", " ").capitalize()).strip()
    sp = organisms.species_slug(name)
    rel_name = f"{label} {rel}"
    safe = lambda s: re.sub(r"[^A-Za-z0-9._-]+", "_", s).strip("_")      # noqa: E731
    tag = "ensembl" if not sub else f"ensembl{sub}"
    files = {"cdna": f"{base}/fasta/{sdir}/cdna/{cdna[0]}",
             "gtf": f"{base}/gtf/{sdir}/{gtfs[0]}"}
    if ncrna:
        files["ncrna"] = f"{base}/fasta/{sdir}/ncrna/{ncrna[0]}"
    if genome:
        files["genomic_fna"] = f"{base}/fasta/{sdir}/dna/{genome}"
    prefix = safe(f"{g['name']}_{asm}_{tag}{rel}")
    return {"name": name, "taxid": int(g.get("species_taxonomy_id") or g.get("taxonomy_id") or 0),
            "common": "", "assembly": g.get("assembly_accession") or "", "assembly_name": asm,
            "source": "ensembl", "division": division, "ens_name": g["name"],
            "species": sp, "release": rel_name, "release_num": rel, "release_date": "",
            "slug": f"{sp}/{safe(asm)}_{tag}{rel}", "urls": files,
            "rna_db": f"{prefix}_rna", "genome_db": f"{prefix}_genomic",
            "annotation": f"{rel_name} (GTF)", "select": "Ensembl canonical"}


def resolve(query: str, log: Optional[Callable[[str], None]] = None) -> dict:
    """A name / taxid → the profile of the newest Ensembl release for a species."""
    say = log or (lambda _m: None)
    g = find_genome(query)
    rel = latest_release(g["division"])
    say(f"Ensembl: {g['name']} ({g['division']}), wydanie {rel}")
    for r in range(rel, rel - 3, -1):
        p = _release_profile(g, r)
        if p:
            return p
    raise ValueError(f"W Ensembl nie znaleziono plików transkryptów dla {g['name']}")


def list_versions(o: dict, log: Optional[Callable[[str], None]] = None) -> List[dict]:
    """Ostatnie wydania Ensembl z danymi gatunku — od najnowszego."""
    g = {"name": o["ens_name"], "division": o["division"],
         "scientific_name": o["name"], "assembly_accession": o.get("assembly", ""),
         "species_taxonomy_id": o.get("taxid")}
    rel = latest_release(g["division"])
    rels = list(range(rel, rel - N_RELEASES, -1))
    with ThreadPoolExecutor(max_workers=6) as ex:
        out = [p for p in ex.map(lambda r: _safe(_release_profile, g, r), rels) if p]
    out.sort(key=lambda p: p["release_num"], reverse=True)
    return out


def _safe(fn, *a):
    try:
        return fn(*a)
    except Exception:                                        # noqa: BLE001
        return None


# ══════════════════════════════════════════════════════════════════════════════
#  BUDOWA DANYCH
# ══════════════════════════════════════════════════════════════════════════════
def build_index(fasta_paths: List[str], gtf: str, folder: str, org: dict, cb=None,
                cancel=None) -> dict:
    """The index from the Ensembl transcripts (cDNA + ncRNA) and the exon
    structure from the GTF."""
    from gyracore_primer.data import custom
    from gyracore_primer.data.datasets import CancelledError, INDEX_NAME, _flush, _say
    custom._say(cb, "Czytam adnotację …", None)
    tx, fmt = custom.parse_annotation(gtf, cb, cancel)
    out_path = os.path.join(folder, INDEX_NAME)
    fa_path = os.path.join(folder, custom.RNA_FASTA)
    con, tmp = custom._new_index(out_path)
    n = multi = withx = mismatch = 0
    batch, seen = [], set()
    with open(fa_path + ".part", "w", encoding="ascii", errors="replace") as fa:
        for path in fasta_paths:
            for tid, desc, seq in custom.iter_fasta(path):
                if cancel is not None and cancel.is_set():
                    con.close()
                    os.remove(tmp)
                    raise CancelledError("przerwano budowę indeksu")
                seq = re.sub(r"[^A-Za-z]", "", seq).upper()
                if len(seq) < 20 or tid in seen:
                    continue
                seen.add(tid)
                nov = re.sub(r"\.\d+$", "", tid)
                t = tx.get(nov) or tx.get(tid)
                exons = [[0, len(seq)]]
                if t:
                    merged = []
                    for s_, e_ in sorted(set(t["exons"])):
                        if merged and s_ <= merged[-1][1]:
                            merged[-1][1] = max(merged[-1][1], e_)
                        else:
                            merged.append([s_, e_])
                    lens = [e_ - s_ + 1 for s_, e_ in merged]
                    if t["strand"] == "-":
                        lens.reverse()
                    if sum(lens) == len(seq):
                        exons, pos = [], 0
                        for ln in lens:
                            exons.append([pos, pos + ln])
                            pos += ln
                    else:
                        mismatch += 1
                    info = t
                else:
                    gid, sym, bt, d = custom.parse_tx_header(tid, desc)
                    info = {"gene_id": gid, "symbol": sym, "biotype": bt, "desc": d,
                            "tags": (), "cds": [], "name": ""}
                    m = re.search(r"\btranscript_biotype:(\S+)", desc)
                    if m:
                        info["biotype"] = m.group(1)
                if not info.get("desc"):
                    m = re.search(r"\bdescription:(.*?)(?:\s+\[Source:|$)", desc)
                    if m:
                        info = dict(info, desc=m.group(1).strip())
                acc = custom._clean_id(tid)
                r = custom._row(acc, info, seq, exons)
                multi += len(exons) > 1
                withx += 1
                batch.append(r)
                fa.write(f">{acc} {custom._fasta_title(r)}\n")
                for i in range(0, len(seq), 80):
                    fa.write(seq[i:i + 80] + "\n")
                n += 1
                if len(batch) >= 2000:
                    _flush(con, batch)
                    batch = []
                    _say(cb, f"Transkrypty: {n:,}".replace(",", " "), None)
    _flush(con, batch)
    if n == 0:
        con.close()
        os.remove(tmp)
        raise ValueError("Pliki Ensembl nie zawierają transkryptów")
    os.replace(fa_path + ".part", fa_path)
    custom._finish_index(con, tmp, out_path, n, {
        "organism": org["name"], "source": "ensembl", "format": fmt,
        "release": org.get("release", ""), "multi_exon": multi, "with_exons": withx,
        "exon_mismatch": mismatch,
        "sources": json.dumps([os.path.basename(p) for p in fasta_paths + [gtf]])})
    _say(cb, f"Indeks gotowy: {n:,} transkryptów".replace(",", " "), 1.0)
    return {"transcripts": n, "multi_exon": multi, "mismatch": mismatch}


def prepare(folder: str, org: dict, want_genome: bool, cb=None, cancel=None,
            download_missing: bool = True) -> dict:
    from gyracore_primer.data import datasets
    from gyracore_primer.data import provenance
    U = org["urls"]
    src = datasets.sources_folder(folder)
    os.makedirs(src, exist_ok=True)
    g = want_genome and U.get("genomic_fna")
    st = datasets.Stages(cb, [("pobieranie transkryptów i adnotacji Ensembl", 30),
                             ("budowa indeksu transkryptów", 20), ("baza BLAST RNA", 25)]
                        + ([("baza BLAST genomowa", 150)] if g else [])
                        + [("metryczka danych (SHA-256)", 6)])

    def get(key, scb):
        path = os.path.join(src, os.path.basename(U[key]))
        if os.path.isfile(path):
            return path
        if not download_missing:
            raise RuntimeError(f"W folderze nie ma {os.path.basename(U[key])}")
        return datasets.download(U[key], path, scb, cancel)
    f = datasets.scan_folder(folder)
    if not f["index"] or not os.path.isfile(os.path.join(folder, "transcripts_rna.fna")):
        scb = st.start(0)
        keys = [k for k in ("cdna", "ncrna", "gtf") if U.get(k)]
        paths = {}
        for i, k in enumerate(keys):
            paths[k] = get(k, lambda m, fr, i=i: scb(m, None if fr is None
                                                     else (i + fr) / len(keys)))
        build_index([paths[k] for k in ("cdna", "ncrna") if k in paths], paths["gtf"], folder,
                    org, st.start(1), cancel)
        for old in datasets._db_files(datasets.blast_db_path(folder, org)):
            try:
                os.remove(old)
            except OSError:
                pass
    cb3 = st.start(2)
    f = datasets.scan_folder(folder)
    if not f["rna_db"]:
        datasets.build_blast_db(os.path.join(folder, "transcripts_rna.fna"),
                               datasets.blast_db_path(folder, org),
                               f"Ensembl RNA {org['name']} {org.get('release', '')} (GyraCore)",
                               cb3, cancel)
    if g:
        gcb = st.start(3)
        f = datasets.scan_folder(folder)
        if not f["genome_db"]:
            fna = get("genomic_fna", lambda m, fr: gcb(m, None if fr is None else fr * 0.4))
            datasets.build_blast_db(fna, datasets.blast_db_path(folder, org, True),
                                   f"{org['name']} {org.get('assembly_name', '')} genomic "
                                   "(GyraCore)", lambda m, fr: gcb(
                                       m, None if fr is None else 0.4 + 0.6 * fr), cancel)
    try:
        provenance.record(folder, org, st.start(len(st.names) - 1), sources_dir=src)
    except Exception as e:                                   # noqa: BLE001
        datasets._say(cb, f"Metryczka danych: {e}", None)
    st.done()
    return datasets.scan_folder(folder)


def blast_only(folder: str, org: dict, genome: bool, cb=None, cancel=None) -> dict:
    return prepare(folder, org, genome, cb, cancel)
