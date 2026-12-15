# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""
gyracore_primer/assays/dna.py — DNA targets (a genome region): ChIP-qPCR,
promoters, assays on DNA.

Input (the "Genes" field in "DNA region" mode), one entry per line or FASTA
records:
  chr1:1,000,000-1,000,400 NAME          coordinates (1-based, inclusive) in the
                                         downloaded genome
  NC_000067.7:1000000-1000400 NAME       the same with a sequence accession
  >NAME [region=100-300]                 or a pasted DNA sequence (FASTA)
  ACGT...

The coordinates are turned into a sequence from the genome BLAST database
(blastdbcmd -range) on the computing side. The specificity of a DNA target is
checked against the genome (places other than its own), not against the
transcriptome. Parsing needs no BLAST (so it also works in the window).
"""

import re
import shutil
import subprocess

from gyracore_primer.system import proc
from typing import Dict, List, Optional, Tuple

MAX_LEN = 20000                          # nt w jednym regionie
# „chr1:1,000,000-1,000,400”, „1:1000000..1000400”, „NC_000067.7:1000000-1000400”
_LOCUS = re.compile(r"^([A-Za-z0-9_.\-]+):([\d,. ]+?)\s*(?:-|–|\.\.)\s*([\d,. ]+)$")
# "chr1 1000000 1000400 NAME" / columns pasted from a spreadsheet or a BED file
_COLS = re.compile(r"^([A-Za-z0-9_.\-]+)[\s,;]+([\d,. ]+?)[\s,;]+([\d,. ]+?)"
                   r"(?:[\s,;]+(.*))?$")


def _num(t: str) -> int:
    return int(re.sub(r"[^\d]", "", t))


def parse_locus(tok: str) -> Optional[Tuple[str, int, int]]:
    """The coordinates of a region from one notation ("chr1:1000-2000").
    Numbered from 1, both ends inclusive — as in genome browsers."""
    m = _LOCUS.match(tok.strip())
    if not m:
        return None
    a, b = _num(m.group(2)), _num(m.group(3))
    return _check_range(tok, m.group(1), a, b)


def _check_range(tok: str, seqid: str, a: int, b: int) -> Tuple[str, int, int]:
    if a < 1 or b < a:
        raise ValueError(f"{tok}: niepoprawny zakres współrzędnych")
    if b - a + 1 > MAX_LEN:
        raise ValueError(f"{tok}: region {b - a + 1} nt — za długi (max {MAX_LEN} nt)")
    return seqid, a, b


def parse_line(line: str) -> Optional[Tuple[str, int, int, str]]:
    """A line holding a region in any of the accepted notations -> (sequence,
    from, to, name). Returns None when the line does not look like
    coordinates."""
    s = line.strip().rstrip(";,")
    if not s:
        return None
    parts = s.replace("\t", " ").split()
    loc = parse_locus(parts[0]) if parts else None
    if loc:
        rest = [p for p in parts[1:] if "=" not in p]
        name = rest[0] if rest and not rest[0].isdigit() else ""
        return loc[0], loc[1], loc[2], name
    m = _COLS.match(s)                       # „chr1 1000 2000 [nazwa]”
    if m and not re.fullmatch(r"[ACGTUNacgtun\s0-9]+", s):
        seqid, a, b = m.group(1), _num(m.group(2)), _num(m.group(3))
        name = (m.group(4) or "").split()[0] if m.group(4) else ""
        if name and ("=" in name or name.isdigit() or name in "+-"):
            name = ""
        sid, a, b = _check_range(s, seqid, a, b)
        return sid, a, b, name
    return None


def _safe(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]", "_", name)[:60] or "region"


def dna_queries(text: str) -> List[Tuple[str, Optional[str], dict]]:
    """Field text → queries [(name, None, {"dna": True, "locus"|"fasta": ...})].

    It accepts whatever can be copied from a genome browser or a spreadsheet:
      chr1:1,000,000-1,000,400 NAME      (also ".." instead of "-", without "chr")
      chr1  1000000  1000400  NAME       (columns — spaces, tabs, semicolons)
      a bare DNA sequence (a blank line separates them) or FASTA records.
    The coordinates are counted from 1, both ends inclusive — as in a genome
    browser.
    """
    from gyracore_primer.engine import design as eng
    loci, fasta_lines = [], []
    for raw in (text or "").splitlines():
        s = raw if raw.lstrip().startswith(">") else raw.split("#", 1)[0]
        s = s.strip()
        if s.startswith(";"):
            continue
        if not s:
            fasta_lines.append("")                 # pusta linia dzieli sekwencje
            continue
        if s.startswith(">"):
            fasta_lines.append(s)
            continue
        if re.fullmatch(r"[ACGTUNacgtun\s0-9|]+", s):
            fasta_lines.append(s)                  # sama sekwencja
            continue
        loc = parse_line(s)
        if loc is None:
            raise ValueError(f"nie rozpoznano linii: {s[:40]} — oczekiwane współrzędne "
                             "(chr1:1000-2000 albo chr1 1000 2000) albo sekwencja DNA")
        seqid, a, b, name = loc
        opts = {"dna": True, "locus": [seqid, a, b]}
        reg = next((p.split("=", 1)[1] for p in s.split() if p.startswith("region=")), None)
        if reg:
            opts["region"] = reg
        loci.append((_safe(name or f"{seqid}_{a}-{b}"), None, opts))
    out = list(loci)
    if any(x.strip() for x in fasta_lines):
        for r in eng.parse_fasta_text("\n".join(fasta_lines), max_len=MAX_LEN):
            r["junctions"] = []                       # DNA: no exon boundaries
            opts = {"dna": True, "fasta": [r]}
            if r.get("region"):
                opts["region"] = r["region"]
            name = r.get("gene") or (f"region{len(out) + 1}" if r.get("auto") else r["id"])
            out.append((_safe(name), r["id"], opts))
    names = [q[0].upper() for q in out]
    dup = sorted({n for n in names if names.count(n) > 1})
    if dup:
        raise ValueError("powtórzone nazwy regionów: " + ", ".join(dup))
    return out


# ── coordinates → a sequence from the genome BLAST database ─────────────────
def seq_aliases(db: str) -> Dict[str, str]:
    """Chromosome names → accessions in the genome database (from the sequence
    descriptions): "chromosome 1" / "chr1" / "1" → NC_000067.7 (RefSeq); in
    Ensembl the accession already is "1"."""
    out: Dict[str, str] = {}
    try:
        r = proc.run(["blastdbcmd", "-db", db, "-entry", "all", "-outfmt", "%a\t%t"],
                           capture_output=True, text=True, timeout=300)
    except (OSError, subprocess.TimeoutExpired):
        return out
    for line in r.stdout.splitlines():
        acc, _, title = line.partition("\t")
        acc = acc.strip()
        if not acc:
            continue
        out.setdefault(acc.upper(), acc)
        base = acc.split(".")[0]
        out.setdefault(base.upper(), acc)
        tl = title.lower()
        m = re.search(r"chromosome[: ]+([0-9xymtw z]+?)(?:[,: ]|$)", tl)
        primary = acc.startswith(("NC_", "CM")) or "dna:chromosome" in tl or \
            not acc.startswith(("NT_", "NW_"))
        if m and primary and "unlocalized" not in tl and "unplaced" not in tl \
                and "alternate" not in tl and "patch" not in tl:
            ch = m.group(1).strip().upper()
            for k in (ch, "CHR" + ch):
                out.setdefault(k, acc)
            if ch == "MT":
                out.setdefault("CHRM", acc)
                out.setdefault("M", acc)
        if re.search(r"mitochondri", tl) and primary:
            for k in ("MT", "CHRM", "CHRMT", "M"):
                out.setdefault(k, acc)
    return out


def fetch_locus(db: str, seqid: str, start: int, end: int,
                aliases: Optional[Dict[str, str]] = None) -> Tuple[str, str]:
    """(akcesja, sekwencja) regionu z bazy BLAST genomu (zbudowanej z -parse_seqids)."""
    if not shutil.which("blastdbcmd"):
        raise RuntimeError("brak programu blastdbcmd (ncbi-blast+)")
    acc = (aliases or {}).get(seqid.upper()) or seqid
    r = proc.run(["blastdbcmd", "-db", db, "-entry", acc, "-range", f"{start}-{end}",
                        "-outfmt", "%s"], capture_output=True, text=True, timeout=300)
    seq = re.sub(r"\s", "", r.stdout).upper()
    if r.returncode != 0 or not seq:
        raise RuntimeError(f"nie znaleziono sekwencji {seqid} w bazie genomu"
                           + (f" ({acc})" if acc != seqid else "")
                           + " — sprawdź nazwę chromosomu i wersję genomu")
    if len(seq) < end - start + 1:
        raise RuntimeError(f"{seqid}:{start}-{end} wykracza poza koniec sekwencji "
                           f"({acc}, {start + len(seq) - 1} nt)")
    return acc, seq
