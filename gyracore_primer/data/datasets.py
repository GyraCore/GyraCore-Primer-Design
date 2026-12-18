# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""
gyracore_primer/data/datasets.py — the data sources for GyraCore Primer Design.

The sequences come only from files on disk — the program does not fetch them
during design. There are two ways to have them:
  1. DOWNLOAD — download the RefSeq data of the chosen organism (the reference
                genome with its annotation; human: GRCh38) into the program's
                folder and build the local index + the BLAST databases.
  2. FOLDER   — point at a folder with files downloaded earlier (gbff, fna,
                BLAST databases, the index); the program works out what is in it.

The local index (refseq_rna.sqlite) is built from the GenBank RefSeq RNA files
(*.gbff[.gz]) and holds, for every transcript: the accession, Gene ID, symbol,
synonyms, description, KEYWORDS (MANE Select / RefSeq Select), the exons, the
CDS and the sequence.
"""

import gzip
import io
import hashlib
import json
import os
import re
import shutil
import sys
import sqlite3
import subprocess

from gyracore_primer.system import proc
import time
import urllib.request
import zlib
from typing import Callable, Dict, List, Optional, Tuple

NCBI_FTP = "https://ftp.ncbi.nlm.nih.gov"
# The addresses of the human data live in the organism profile
# (organisms.HUMAN["urls"]) —
# one place, so that they cannot drift apart; what stays here is only the
# fallback source of GenBank RNA: the files split into parts in the mRNA_Prot
# directory.
MRNA_PROT_DIR = f"{NCBI_FTP}/refseq/H_sapiens/mRNA_Prot"

INDEX_NAME = "refseq_rna.sqlite"
from gyracore_primer.data.migrate import (ORG_DIR, LEGACY_ORG_DIR, SOURCES_DIR,  # noqa: E402
                        LEGACY_SOURCES_DIR, pick)
# data of other organisms: <folder>/organisms/<species_genome>; downloaded files:
# <folder>/sources


def _org(org: Optional[dict]) -> dict:
    if org:
        return org
    from gyracore_primer.data import organisms
    return organisms.HUMAN


def org_folder(base: str, org: Optional[dict]) -> str:
    """The data folder of one VERSION of an organism's data:
    <folder>/organisms/<Species>/<assembly_release> (the slug
    "Species/version"). A profile without a slug (from before 1.26.0, before the
    migration) — the main folder."""
    o = _org(org)
    if not o.get("slug"):
        return base
    return os.path.join(pick(base, ORG_DIR, LEGACY_ORG_DIR), *o["slug"].split("/"))


def sources_folder(folder: str) -> str:
    """The folder of downloaded files (the older "zrodla" when only that one
    exists — e.g. with an unfinished download to resume)."""
    return pick(folder, SOURCES_DIR, LEGACY_SOURCES_DIR)
RNA_DB_NAME = "GRCh38_latest_rna"
GENOME_DB_NAME = "GRCh38_latest_genomic"


def index_path(folder: str) -> str:
    """Where the sequence index lives inside the data version folder — the same
    place the index build writes to."""
    return os.path.join(folder, INDEX_NAME)


def blast_db_name(org: Optional[dict], genome: bool = False) -> str:
    """The name of this organism's BLAST database (without the extension), from
    the organism profile. Profiles from before 1.26.0 had no such fields — then
    the human names are used."""
    o = _org(org)
    return o.get("genome_db" if genome else "rna_db") or \
        (GENOME_DB_NAME if genome else RNA_DB_NAME)


def blast_db_path(folder: str, org: Optional[dict], genome: bool = False) -> str:
    """Where the program keeps this organism's BLAST database:
    <folder>/blast/<name>. One source of truth — the database build writes here
    and the program window suggests the same place."""
    return os.path.join(folder, "blast", blast_db_name(org, genome))

SIZES_HINT = {
    "rna_gbff": "ok. 0,5–1 GB do pobrania, indeks ok. 0,3 GB",
    "rna_fna": "ok. 0,1 GB do pobrania, baza BLAST ok. 0,5 GB",
    "genomic_fna": "ok. 1 GB do pobrania, baza BLAST ok. 3–4 GB (opcjonalna)",
    "genomic_gff": "ok. 0,05–0,1 GB do pobrania (struktura egzonów)",
}

Progress = Optional[Callable[[str, Optional[float]], None]]   # (a description, a fraction 0..1 or None)


class CancelledError(Exception):
    pass


class Stages:
    """The progress of a WHOLE operation made of stages (e.g. download → index →
    BLAST databases). Every stage has a weight (its rough share of the time);
    the bar grows across all the stages and is full only at the end, and the
    description reads "Step i/n — stage: ...". A stage with unknown progress
    (frac None) holds the bar at the start of its own section."""

    def __init__(self, cb: Progress, stages: List[Tuple[str, float]]):
        self.outer = cb
        self.names = [n for n, _w in stages]
        tot = sum(w for _n, w in stages) or 1.0
        self.bounds, acc = [], 0.0
        for _n, w in stages:
            self.bounds.append((acc / tot, (acc + w) / tot))
            acc += w

    def start(self, i: int) -> Progress:
        lo, hi = self.bounds[i]
        head = f"Krok {i + 1}/{len(self.names)} — {self.names[i]}"
        _say(self.outer, head + " …", lo)

        def cb(msg, frac):
            v = lo if frac is None else lo + (hi - lo) * min(max(frac, 0.0), 1.0) * 0.999
            _say(self.outer, f"{head}: {msg}", v)
        return cb

    def done(self, msg: str = "Gotowe") -> None:
        _say(self.outer, msg, 1.0)


# ── a cache of the checks (the BLAST databases and the index are checked once,
#    then only when their files change: size / modification time) ────────────
_CACHE_FILE = os.path.join(os.path.expanduser("~"), ".cache", "gyracore-primer",
                           "kontrole.json")


def _signature(paths) -> list:
    sig = []
    for p in sorted(set(paths)):
        try:
            st = os.stat(p)
            sig.append([p, st.st_size, int(st.st_mtime)])
        except OSError:
            pass
    return sig


def _cached(kind: str, paths, fn):
    sig = _signature(paths)
    if not sig:
        return fn()
    key = kind + "|" + json.dumps(sig)
    try:
        with open(_CACHE_FILE, encoding="utf-8") as fh:
            cache = json.load(fh)
    except (OSError, ValueError):
        cache = {}
    if key in cache:
        return cache[key]
    val = fn()
    prefix = kind + "|" + json.dumps([[sig[0][0]]])[:-2]       # ta sama baza, stare pliki
    cache = {k: v for k, v in cache.items() if not k.startswith(prefix)}
    cache[key] = val
    try:
        os.makedirs(os.path.dirname(_CACHE_FILE), exist_ok=True)
        with open(_CACHE_FILE, "w", encoding="utf-8") as fh:
            json.dump(cache, fh)
    except OSError:
        pass
    return val


def _db_key_files(db: str) -> List[str]:
    return [db + e for e in (".nal", ".nin", ".nsq", ".ndb", ".00.nin", ".00.nsq")
            if os.path.isfile(db + e)]


def _say(cb: Progress, msg: str, frac: Optional[float] = None) -> None:
    if cb:
        cb(msg, frac)


# ══════════════════════════════════════════════════════════════════════════════
#  POBIERANIE
# ══════════════════════════════════════════════════════════════════════════════
def http_ok(url: str, timeout: float = 8.0) -> Tuple[bool, str]:
    """Czy adres odpowiada (HEAD). Zwraca (ok, opis)."""
    try:
        req = urllib.request.Request(url, method="HEAD",
                                     headers={"User-Agent": "GyraCore-PrimerDesign"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return (200 <= r.status < 400), f"HTTP {r.status}"
    except Exception as e:                                   # noqa: BLE001
        return False, f"{type(e).__name__}: {e}"


#: md5 sums from md5checksums.txt, remembered per directory for the run
_MD5_DIR: Dict[str, Dict[str, str]] = {}


def remote_md5(url: str, timeout: float = 30.0) -> str:
    """The md5 sum of a file as given by the server, or "" when it publishes none.

    NCBI puts a `md5checksums.txt` file in the assembly directory, with lines
    ``<md5>  ./<name>``. One download covers the whole directory, so we keep it
    for the lifetime of the program. The "GRCh38_latest" shortcut directory and
    the Ensembl servers have no such file — then we return "" and the download
    goes on without verification (the program promises nothing else anywhere).
    """
    base, name = url.rsplit("/", 1)
    if base not in _MD5_DIR:
        sums: Dict[str, str] = {}
        try:
            req = urllib.request.Request(f"{base}/md5checksums.txt",
                                         headers={"User-Agent": "GyraCore-PrimerDesign"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                if r.headers.get_content_type() in ("text/plain", "application/octet-stream"):
                    for line in r.read(8 << 20).decode("ascii", "replace").splitlines():
                        parts = line.split()
                        if len(parts) == 2 and len(parts[0]) == 32:
                            sums[os.path.basename(parts[1])] = parts[0].lower()
        except Exception:                                    # noqa: BLE001
            sums = {}                                        # no file: not an error
        _MD5_DIR[base] = sums
    return _MD5_DIR[base].get(name, "")


def file_md5(path: str, cancel=None) -> str:
    h = hashlib.md5()                                        # noqa: S324 - suma od serwera
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            if cancel is not None and cancel.is_set():
                raise CancelledError("przerwano")
            h.update(chunk)
    return h.hexdigest()


def _part_mark(part: str, url: str, done: int) -> None:
    """Zapisuje obok .part, z czego pochodzi fragment (adres i rozmiar)."""
    try:
        with open(part + ".json", "w", encoding="utf-8") as fh:
            json.dump({"url": url, "done": done}, fh)
    except OSError:
        pass


def _part_usable(part: str, url: str, have: int) -> bool:
    """Whether an unfinished .part file comes from the same download.

    The file name alone does not guarantee it: after a data release changes,
    a different file sits at the same address, and appending to the old .part
    would silently give a damaged index or BLAST database. So next to the .part
    we keep a small description (the address and the size of the downloaded
    fragment) and resume only when it matches.
    """
    try:
        with open(part + ".json", encoding="utf-8") as fh:
            meta = json.load(fh)
    except (OSError, ValueError):
        return False
    return meta.get("url") == url and int(meta.get("done", -1)) == have


def download(url: str, dest: str, cb: Progress = None, cancel=None,
             md5: str = "", verify: bool = True) -> str:
    """Downloads a file with resuming (a .part file) and checks the md5 sum.
    Returns the path.

    `md5` — a sum known from elsewhere; when there is none and `verify` is on,
    the program asks the server for `md5checksums.txt`. A mismatching sum
    deletes the file and raises an error: a damaged file is better downloaded
    again than built into an index.
    """
    os.makedirs(os.path.dirname(dest) or ".", exist_ok=True)
    part = dest + ".part"
    have = os.path.getsize(part) if os.path.exists(part) else 0
    if have and not _part_usable(part, url, have):
        _say(cb, f"{os.path.basename(dest)}: porzucony fragment nie pasuje do tego "
                 f"pobierania — zaczynam od początku", None)
        for f in (part, part + ".json"):
            try:
                os.remove(f)
            except OSError:
                pass
        have = 0
    headers = {"User-Agent": "GyraCore-PrimerDesign"}
    if have:
        headers["Range"] = f"bytes={have}-"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=60) as r:
        if have and r.status != 206:          # the server does not resume — start over
            have = 0
        total = r.headers.get("Content-Length")
        total = (int(total) + have) if total else None
        mode = "ab" if have else "wb"
        done = have
        t0 = time.time()
        with open(part, mode) as fh:
            while True:
                if cancel is not None and cancel.is_set():
                    raise CancelledError("przerwano pobieranie")
                chunk = r.read(1 << 20)
                if not chunk:
                    break
                fh.write(chunk)
                done += len(chunk)
                speed = (done - have) / max(time.time() - t0, 1e-6) / 1e6
                _say(cb, f"Pobieranie {os.path.basename(dest)}: {done / 1e6:,.0f}"
                         + (f" / {total / 1e6:,.0f}" if total else "") + f" MB "
                         f"({speed:.1f} MB/s)", (done / total) if total else None)
                _part_mark(part, url, done)
    want = (md5 or (remote_md5(url) if verify else "")).lower()
    if want:
        _say(cb, f"{os.path.basename(dest)}: sprawdzam sumę kontrolną", None)
        got = file_md5(part, cancel)
        if got != want:
            for f in (part, part + ".json"):
                try:
                    os.remove(f)
                except OSError:
                    pass
            raise RuntimeError(f"suma kontrolna pobranego pliku {os.path.basename(dest)} "
                               f"się nie zgadza (serwer: {want}, pobrany plik: {got}) — "
                               f"plik usunięty, spróbuj pobrać ponownie")
        _say(cb, f"{os.path.basename(dest)}: suma kontrolna zgodna", None)
    os.replace(part, dest)
    try:
        os.remove(part + ".json")
    except OSError:
        pass
    return dest


def list_mrna_prot_gbff(timeout: float = 30.0, base: str = "") -> List[str]:
    """The addresses of the human.N.rna.gbff.gz files (the fallback source).

    `base` comes from the organism profile (`mrna_prot`), so that the address
    lives in one place; without it we use the default for human.
    """
    base = (base or MRNA_PROT_DIR).rstrip("/")
    req = urllib.request.Request(base + "/",
                                 headers={"User-Agent": "GyraCore-PrimerDesign"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        html = r.read().decode("utf-8", "replace")
    names = sorted(set(re.findall(r'href="(human\.\d+\.rna\.gbff\.gz)"', html)),
                   key=lambda x: int(x.split(".")[1]))
    return [f"{base}/{n}" for n in names]


def download_rna_gbff(folder: str, cb: Progress = None, cancel=None,
                      org: Optional[dict] = None) -> List[str]:
    """The GenBank RefSeq RNA of an organism: one *_rna.gbff.gz file; for human,
    when that is missing, the human.N.rna.gbff.gz parts from mRNA_Prot."""
    o = _org(org)
    url = o["urls"]["rna_gbff"]
    dest = os.path.join(folder, os.path.basename(url))
    ok, _ = http_ok(url)
    if ok or not o.get("mrna_prot"):
        return [download(url, dest, cb, cancel)]
    _say(cb, f"Brak {os.path.basename(url)} — pobieram części z mRNA_Prot", None)
    out = []
    urls = list_mrna_prot_gbff(base=o.get("mrna_prot", ""))
    if not urls:
        raise RuntimeError("Nie znaleziono plików GenBank RNA na serwerze NCBI")
    sub = os.path.join(folder, "mRNA_Prot")
    for i, u in enumerate(urls, 1):
        _say(cb, f"Część {i}/{len(urls)}", None)
        out.append(download(u, os.path.join(sub, os.path.basename(u)), cb, cancel))
    return out


# ══════════════════════════════════════════════════════════════════════════════
#  LOKALNY INDEKS RefSeq RNA (sqlite)
# ══════════════════════════════════════════════════════════════════════════════
SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS tx (
  acc TEXT PRIMARY KEY, acc_nov TEXT, gene_id TEXT, symbol TEXT, synonyms TEXT,
  description TEXT, keywords TEXT, is_coding INTEGER, exons TEXT, length INTEGER,
  seq BLOB, cds TEXT);
"""
INDEXES = """
CREATE INDEX IF NOT EXISTS ix_gene ON tx(gene_id);
CREATE INDEX IF NOT EXISTS ix_sym ON tx(symbol COLLATE NOCASE);
CREATE INDEX IF NOT EXISTS ix_nov ON tx(acc_nov);
"""

_RANGE = re.compile(r"(\d+)\.\.[<>]?(\d+)")
# The CDS in a GenBank RNA record: the position in transcript coordinates, e.g.
# "61..1041",
# "<1..1041" (incomplete), more rarely join(...) or complement(...) — we skip
# those
_CDS_SIMPLE = re.compile(r"^[<]?(\d+)\.\.[>]?(\d+)$")
CDS_RULE = "1"            # 1: the cds column (the ORF position) in the index


def _open_text(path: str):
    if path.endswith(".gz"):
        return io.TextIOWrapper(gzip.open(path, "rb"), encoding="utf-8", errors="replace")
    return open(path, encoding="utf-8", errors="replace")


def _qual(lines: List[str], name: str) -> Optional[str]:
    """The value of the /name="..." qualifier (it may span several lines)."""
    key = f'/{name}="'
    for i, l in enumerate(lines):
        s = l.strip()
        if s.startswith(key):
            val = s[len(key):]
            j = i
            while not val.endswith('"') and j + 1 < len(lines):
                j += 1
                val += " " + lines[j].strip()
            return val.rstrip('"')
    return None


def parse_gbff_record(lines: List[str]) -> Optional[dict]:
    """A fast parser of a GenBank mRNA record (without Biopython — the index is
    built from some 200 thousand records)."""
    top: Dict[str, List[str]] = {}
    cur = None
    feats: List[Tuple[str, str, List[str]]] = []
    seq_parts: List[str] = []
    section = "head"
    for l in lines:
        if section == "origin":
            seq_parts.append("".join(ch for ch in l if ch.isalpha()))
            continue
        if l.startswith("ORIGIN"):
            section = "origin"
            continue
        if l.startswith("FEATURES"):
            section = "features"
            continue
        if section == "features":
            if len(l) > 21 and l[5] != " " and l[:5] == "     ":
                ftype = l[5:21].strip()
                feats.append((ftype, l[21:].strip(), []))
            elif feats:
                s = l[21:].rstrip() if len(l) > 21 else l.strip()
                if s.startswith("/") or not feats[-1][2]:
                    if s.startswith("/"):
                        feats[-1][2].append(s)
                    else:            # kontynuacja lokalizacji
                        feats[-1] = (feats[-1][0], feats[-1][1] + s, feats[-1][2])
                else:
                    feats[-1][2].append(s)
            continue
        if l[:12].strip() and not l.startswith(" "):
            cur = l[:12].strip()
            top.setdefault(cur, []).append(l[12:].strip())
        elif cur:
            top[cur].append(l.strip())
    ver = (top.get("VERSION") or [""])[0].split()
    if not ver:
        return None
    acc = ver[0]
    gene_id = symbol = synonyms = None
    exons = []
    is_coding = False
    cds = ""
    for ftype, loc, quals in feats:
        if ftype == "gene" and gene_id is None:
            symbol = _qual(quals, "gene")
            synonyms = _qual(quals, "gene_synonym")
            for q in quals:
                m = re.search(r'/db_xref="GeneID:(\d+)"', q)
                if m:
                    gene_id = m.group(1)
        elif ftype == "exon":
            m = _RANGE.search(loc)
            if m:
                exons.append((int(m.group(1)) - 1, int(m.group(2))))
            elif loc.strip("<>").isdigit():
                p = int(loc.strip("<>"))
                exons.append((p - 1, p))
        elif ftype == "CDS":
            is_coding = True
            if not cds:
                cds = _cds_span(loc)
    seq = "".join(seq_parts).upper()
    return {
        "acc": acc, "acc_nov": re.sub(r"\.\d+$", "", acc), "gene_id": gene_id or "",
        "symbol": symbol or "", "synonyms": synonyms or "",
        "description": " ".join(top.get("DEFINITION", [])),
        "keywords": " ".join(top.get("KEYWORDS", [])),
        "is_coding": int(is_coding), "exons": json.dumps(sorted(exons)),
        "length": len(seq), "seq": zlib.compress(seq.encode("ascii"), 6), "cds": cds,
    }


def _cds_span(loc: str) -> str:
    """The CDS position from a GenBank RNA record -> "start-end" (0-based,
    half-open) in transcript coordinates; "" when it is composite
    (join/complement) or unreadable. An incomplete CDS (< or >) is marked with
    the suffix "p" — the frame may be unknown."""
    t = loc.strip()
    m = _CDS_SIMPLE.match(t)
    if not m:
        return ""
    a, b = int(m.group(1)), int(m.group(2))
    if a < 1 or b < a:
        return ""
    return f"{a - 1}-{b}" + ("p" if ("<" in t or ">" in t) else "")


def iter_gbff(paths: List[str]):
    for path in paths:
        buf: List[str] = []
        with _open_text(path) as fh:
            for line in fh:
                if line.startswith("//"):
                    if buf:
                        yield buf
                    buf = []
                else:
                    buf.append(line.rstrip("\n"))


def build_index(gbff_paths: List[str], out_path: str, cb: Progress = None,
                cancel=None, organism: str = "Homo sapiens", version: str = "") -> int:
    """Builds refseq_rna.sqlite from the GenBank RNA files. Returns the number of
    records."""
    tmp = out_path + ".building"
    if os.path.exists(tmp):
        os.remove(tmp)
    con = sqlite3.connect(tmp)
    con.executescript(SCHEMA)
    total_bytes = sum(os.path.getsize(p) for p in gbff_paths) or 1
    n = withx = 0
    batch = []
    t0 = time.time()
    for rec_lines in iter_gbff(gbff_paths):
        if cancel is not None and cancel.is_set():
            con.close()
            os.remove(tmp)
            raise CancelledError("przerwano budowę indeksu")
        r = parse_gbff_record(rec_lines)
        if not r or not r["acc"].startswith(("NM_", "NR_", "XM_", "XR_")):
            continue
        batch.append(r)
        n += 1
        withx += r["exons"] != "[]"
        if len(batch) >= 2000:
            _flush(con, batch)
            batch = []
            _say(cb, f"Indeks RefSeq: {n:,} transkryptów ({time.time() - t0:.0f} s)", None)
    _flush(con, batch)
    con.executescript(INDEXES)
    con.executemany("INSERT OR REPLACE INTO meta VALUES (?,?)", [
        ("built", time.strftime("%Y-%m-%d %H:%M")), ("records", str(n)),
        ("sources", json.dumps([os.path.basename(p) for p in gbff_paths])),
        ("organism", organism), ("bytes", str(total_bytes)), ("release", version),
        ("with_exons", str(withx)), ("cds_rule", CDS_RULE)])
    con.commit()
    con.close()
    os.replace(tmp, out_path)
    _say(cb, f"Indeks gotowy: {n:,} transkryptów", 1.0)
    return n


def _flush(con, batch):
    con.executemany(
        "INSERT OR REPLACE INTO tx VALUES (:acc,:acc_nov,:gene_id,:symbol,:synonyms,"
        ":description,:keywords,:is_coding,:exons,:length,:seq,:cds)", batch)
    con.commit()


class LocalRefSeq:
    """Reading the local index: all the transcripts of a gene from the downloaded
    data."""

    def __init__(self, path: str):
        if not os.path.isfile(path):
            raise FileNotFoundError(f"Brak lokalnego indeksu: {path}")
        self.path = path
        self.con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)

    def info(self) -> dict:
        return dict(self.con.execute("SELECT key, value FROM meta").fetchall())

    def resolve(self, query: str) -> Tuple[str, str]:
        q = query.strip()
        if q.isdigit():
            row = self.con.execute("SELECT gene_id, symbol FROM tx WHERE gene_id=? LIMIT 1",
                                   (q,)).fetchone()
        elif re.match(r"^(NM|NR|XM|XR)_\d+", q, re.I):
            row = self.con.execute("SELECT gene_id, symbol FROM tx WHERE acc_nov=? LIMIT 1",
                                   (re.sub(r"\.\d+$", "", q.upper()),)).fetchone()
        else:
            row = self.con.execute("SELECT gene_id, symbol FROM tx WHERE symbol=? "
                                   "COLLATE NOCASE LIMIT 1", (q,)).fetchone()
            if not row:
                # a custom organism / Ensembl: a Gene ID (e.g. ENSG..., locus_tag) or a
                # transcript accession (e.g. ENST..., TRINITY_...), with or without a version
                nov = re.sub(r"\.\d+$", "", q)
                row = self.con.execute(
                    "SELECT gene_id, symbol FROM tx WHERE gene_id=? COLLATE NOCASE "
                    "OR gene_id=? COLLATE NOCASE LIMIT 1", (q, nov)).fetchone() or \
                    self.con.execute(
                        "SELECT gene_id, symbol FROM tx WHERE acc=? COLLATE NOCASE "
                        "OR acc_nov=? COLLATE NOCASE LIMIT 1", (q, nov)).fetchone()
        if row and row[0]:
            return row[0], row[1]
        hint = ""
        if not q.isdigit():
            like = self.con.execute(
                "SELECT DISTINCT symbol, gene_id FROM tx WHERE ('; '||synonyms||';') "
                "LIKE ? COLLATE NOCASE LIMIT 5", (f"%; {q};%",)).fetchall()
            if like:
                hint = (" — symbol jest synonimem: "
                        + ", ".join(f"{s} (Gene ID {g})" for s, g in like)
                        + ". Podaj oficjalny symbol lub Gene ID.")
        raise ValueError(f"Nie znaleziono genu '{q}' w lokalnej bazie{hint}")

    def has_cds(self) -> bool:
        """Whether the index has a column with the CDS position (indexes from before
        2.1.0 do not)."""
        if self._has_cds is None:
            cols = {r[1] for r in self.con.execute("PRAGMA table_info(tx)")}
            self._has_cds = "cds" in cols
        return self._has_cds

    def transcripts_for(self, query: str):
        from gyracore_primer.engine.design import Transcript          # import leniwy (bez cyklu)
        gid, sym = self.resolve(query)
        cds_col = ", cds" if self.has_cds() else ", '' AS cds"
        rows = self.con.execute(
            f"SELECT acc, description, keywords, is_coding, exons, seq{cds_col} FROM tx "
            "WHERE gene_id=? ORDER BY acc", (gid,)).fetchall()
        out = []
        for acc, desc, kw, coding, exons, seq, cds in rows:
            ex = json.loads(exons)
            sq = zlib.decompress(seq).decode("ascii")
            L = len(sq)
            kwl = (kw or "").lower()
            junctions = sorted({s for s, _ in ex[1:] if 0 < s < L})
            n_ex = len(ex)
            if n_ex <= 1:                       # GenBank without exons -> the structure comes from the GFF
                g = self.gff_junctions(acc)
                if g is not None:
                    junctions = sorted({j for j in g if 0 < j < L})
                    n_ex = len(junctions) + 1
            out.append(Transcript(
                accession=acc, sequence=sq, description=desc, is_coding=bool(coding),
                is_nmd=bool(re.search(r"nonsense.mediated|NMD", desc or "", re.I)),
                exon_junctions=junctions, exon_count=n_ex, is_mane="mane select" in kwl,
                is_refseq_select="refseq select" in kwl, is_canonical="canonical" in kwl,
                **cds_fields(cds, L)))
        return gid, sym, out

    _has_cds = None

    def has_gff(self) -> bool:
        return bool(self.con.execute("SELECT name FROM sqlite_master WHERE type='table' "
                                     "AND name='gff_struct'").fetchone())

    def gff_junctions(self, acc: str):
        if not self.has_gff():
            return None
        row = self.con.execute("SELECT junctions FROM gff_struct WHERE acc=?", (acc,)).fetchone()
        if row is None:
            row = self.con.execute("SELECT junctions FROM gff_struct WHERE acc_nov=? LIMIT 1",
                                   (re.sub(r"\.\d+$", "", acc),)).fetchone()
        return None if row is None else json.loads(row[0])

    def exon_coverage(self) -> Tuple[int, int]:
        """(the number of transcripts, the number of transcripts with an exon
        structure)."""
        return tuple(_cached("exons", [self.path], self._exon_coverage))

    def _exon_coverage(self):
        meta = self.info()
        if meta.get("with_exons") and meta.get("records"):
            # stored while the index was built — no need to scan the whole table (slow on
            # dysku Windows widzianym z WSL)
            return int(meta["records"]), int(meta["with_exons"])
        total = self.con.execute("SELECT COUNT(*) FROM tx").fetchone()[0]
        if self.has_gff():
            withx = self.con.execute(
                "SELECT COUNT(*) FROM tx WHERE exons != '[]' "
                "OR acc IN (SELECT acc FROM gff_struct)").fetchone()[0]
        else:
            withx = self.con.execute(
                "SELECT COUNT(*) FROM tx WHERE exons != '[]'").fetchone()[0]
        return total, withx


# ══════════════════════════════════════════════════════════════════════════════
#  THE EXON STRUCTURE FROM A GENOME ANNOTATION (RefSeq GFF3)
# ══════════════════════════════════════════════════════════════════════════════
_TX_RE = re.compile(r"^[NX][MR]_\d+\.\d+$")


def _gff_attrs(col: str) -> Dict[str, str]:
    out = {}
    for part in col.rstrip("\n").split(";"):
        if "=" in part:
            k, v = part.split("=", 1)
            out[k] = v
    return out


GFF_RULE = "2"            # 2: exons are accepted even with a poly(A) tail that is not in the genome
POLYA_MAX = 300


def _tail_is_polya(con, acc: str, n: int) -> bool:
    row = con.execute("SELECT seq FROM tx WHERE acc=?", (acc,)).fetchone()
    if not row or not row[0]:
        return False
    seq = zlib.decompress(row[0]).decode("ascii") if isinstance(row[0], bytes) else row[0]
    tail = seq[-n:].upper()
    return len(tail) == n and set(tail) <= {"A"}


def gff_outdated(index_path: str) -> bool:
    """An exon structure built from a GFF by the older rule (no poly(A) tail)."""
    try:
        db = LocalRefSeq(index_path)
        if not db.has_gff():
            return False
        row = db.con.execute("SELECT value FROM meta WHERE key='gff_rule'").fetchone()
        return (row[0] if row else "1") != GFF_RULE
    except Exception:                                        # noqa: BLE001
        return False


def build_gff_exons(gff_path: str, index_path: str, cb: Progress = None, cancel=None) -> int:
    """Adds a gff_struct table to the index: the positions of the exon-exon
    junctions in TRANSCRIPT COORDINATES (0-based, the 1st base of the next
    exon).

    Source 1 (exact): cDNA_match with the attribute Target=<accession> <from>
    <to> — every segment of the transcript-to-genome alignment corresponds to an
    exon, and Target gives its position in the transcript itself (differences
    from the genome included).
    Source 2: the exons (transcript_id=...) — their lengths in 5'→3' order; used
    only when the lengths add up to the transcript length in the index.
    Chromosome sequences (NC_) are preferred over alternative loci."""
    con = sqlite3.connect(index_path)
    lengths = dict(con.execute("SELECT acc, length FROM tx").fetchall())
    match: Dict[str, Dict[str, list]] = {}
    exons: Dict[str, Dict[str, list]] = {}
    n = 0
    t0 = time.time()
    with _open_text(gff_path) as fh:
        for line in fh:
            if line.startswith("#"):
                continue
            n += 1
            if n % 500000 == 0:
                if cancel is not None and cancel.is_set():
                    con.close()
                    raise CancelledError("przerwano odczyt GFF")
                _say(cb, f"Struktura egzonów (GFF): {n:,} linii ({time.time() - t0:.0f} s)"
                     .replace(",", " "), None)
            cols = line.split("\t", 8)
            if len(cols) < 9:
                continue
            ftype = cols[2]
            if ftype in ("cDNA_match", "match"):
                a = _gff_attrs(cols[8])
                tgt = a.get("Target", "").split()
                if len(tgt) >= 3 and _TX_RE.match(tgt[0]) and tgt[0] in lengths:
                    match.setdefault(tgt[0], {}).setdefault(cols[0], []).append(
                        (int(tgt[1]), int(tgt[2])))
            elif ftype == "exon":
                a = _gff_attrs(cols[8])
                acc = a.get("transcript_id", "")
                if acc in lengths:
                    exons.setdefault(acc, {}).setdefault(cols[0], []).append(
                        (int(cols[3]), int(cols[4]), cols[6]))

    def pick(by_seq):
        keys = sorted(by_seq, key=lambda k: (not k.startswith("NC_"), k))
        return by_seq[keys[0]]

    rows = []
    for acc in set(match) | set(exons):
        L = lengths.get(acc, 0)
        junctions = None
        src = ""
        if acc in match:
            segs = sorted(pick(match[acc]))
            junctions = [ts - 1 for ts, _te in segs[1:] if 0 < ts - 1 < L]
            src = "cDNA_match"
        if junctions is None and acc in exons:
            ex = pick(exons[acc])
            strand = ex[0][2]
            ex.sort(key=lambda e: e[0], reverse=(strand == "-"))
            lens = [e[1] - e[0] + 1 for e in ex]
            extra = L - sum(lens)
            # the transcript is longer than the exons only by the poly(A) tail at the 3′ end
            # (which is not in
            # the genome): the exon boundaries counted from the 5′ end are correct
            polya = 0 < extra <= POLYA_MAX and _tail_is_polya(con, acc, extra)
            if extra == 0 or polya:
                cum, junctions = 0, []
                for ln in lens[:-1]:
                    cum += ln
                    junctions.append(cum)
                src = "exon+polyA" if polya else "exon"
        if junctions is not None:
            rows.append((acc, re.sub(r"\.\d+$", "", acc), src, json.dumps(junctions),
                         len(junctions) + 1))
    con.execute("DROP TABLE IF EXISTS gff_struct")
    con.execute("CREATE TABLE gff_struct (acc TEXT PRIMARY KEY, acc_nov TEXT, source TEXT, "
                "junctions TEXT, n_exons INTEGER)")
    con.executemany("INSERT OR REPLACE INTO gff_struct VALUES (?,?,?,?,?)", rows)
    con.execute("CREATE INDEX IF NOT EXISTS ix_gff_nov ON gff_struct(acc_nov)")
    con.execute("INSERT OR REPLACE INTO meta VALUES ('gff', ?)", (os.path.basename(gff_path),))
    con.execute("INSERT OR REPLACE INTO meta VALUES ('gff_transcripts', ?)", (str(len(rows)),))
    con.execute("INSERT OR REPLACE INTO meta VALUES ('gff_rule', ?)", (GFF_RULE,))
    con.execute("DELETE FROM meta WHERE key='with_exons'")      # it will be computed once, from scratch
    con.commit()
    con.close()
    _say(cb, f"Struktura egzonów: {len(rows):,} transkryptów".replace(",", " "), 1.0)
    return len(rows)


def cds_fields(cds: str, length: int) -> dict:
    """The notation "start-end[p]" -> the transcript fields (the ORF). Outside the
    sequence -> nothing."""
    t = (cds or "").strip()
    if not t:
        return {}
    partial = t.endswith("p")
    try:
        a, b = (int(x) for x in t.rstrip("p").split("-", 1))
    except ValueError:
        return {}
    if a < 0 or b > length or b - a < 6:
        return {}
    return {"cds_start": a, "cds_end": b, "cds_partial": partial}


def cds_outdated(index_path: str) -> bool:
    """An index built before 2.1.0 — without the CDS position (needed for
    cloning)."""
    try:
        db = LocalRefSeq(index_path)
        if (db.info().get("source") or "").startswith("custom"):
            return False
        row = db.con.execute("SELECT value FROM meta WHERE key='cds_rule'").fetchone()
        return (row[0] if row else "") != CDS_RULE
    except Exception:                                        # noqa: BLE001
        return False


def index_needs_gff(index_path: str) -> bool:
    """An index in which fewer than half of the transcripts have exons from
    GenBank, and the structures from the GFF have not been added yet."""
    try:
        db = LocalRefSeq(index_path)
        if db.has_gff():
            return False
        total, withx = db.exon_coverage()
        return total > 0 and withx < total * 0.5
    except Exception:                                        # noqa: BLE001
        return False


# ══════════════════════════════════════════════════════════════════════════════
#  BAZY BLAST
# ══════════════════════════════════════════════════════════════════════════════
def blast_db_exists(db: str) -> bool:
    return bool(db) and any(os.path.isfile(db + e) for e in (".nal", ".nin", ".nsq", ".00.nin"))


def blast_db_info(db: str) -> Optional[dict]:
    """blastdbcmd -info: liczba sekwencji i liter (None = baza nieczytelna)."""
    if not shutil.which("blastdbcmd") or not blast_db_exists(db):
        return None
    return _cached("info", _db_key_files(db), lambda: _blast_db_info(db))


def _blast_db_info(db: str) -> Optional[dict]:
    try:
        from gyracore_primer.system import blast
        where, name = blast.local(db)
        r = proc.run(["blastdbcmd", "-db", name, "-info"], capture_output=True,
                           text=True, timeout=60, cwd=where or None)
    except Exception:                                        # noqa: BLE001
        return None
    if r.returncode != 0:
        return None
    m = re.search(r"([\d,]+) sequences; ([\d,]+) total bases", r.stdout)
    if not m:
        return {"sequences": None, "bases": None, "parse_seqids": None}
    return {"sequences": int(m.group(1).replace(",", "")),
            "bases": int(m.group(2).replace(",", "")),
            "parse_seqids": None}


def blast_db_has_seqids(db: str, probe: Optional[str] = None) -> bool:
    """Whether the database was built with -parse_seqids (NM_/NC_ accessions
    instead of numbers)."""
    if not shutil.which("blastdbcmd") or not blast_db_exists(db):
        return False
    return _cached("seqids", _db_key_files(db), lambda: _has_seqids(db))


def _has_seqids(db: str) -> bool:
    # the first accession from the database — we read one line only and end blastdbcmd
    try:
        from gyracore_primer.system import blast
        where, name = blast.local(db)
        p = proc.popen(["blastdbcmd", "-db", name, "-entry", "all", "-outfmt", "%a"],
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                             cwd=where or None)
        first = (p.stdout.readline() or "").strip()
        p.kill()
        p.wait()
    except OSError:
        return False
    # without -parse_seqids blastdbcmd gives ordinal numbers (BL_ORD_ID:0)
    return bool(first) and not re.match(r"^(BL_ORD_ID|No ID|N/A)|^\d+$", first, re.I)


def _build_blast_db_via_file(fasta_gz: str, out_base: str, title: str, cb: Progress,
                             cancel) -> str:
    """The same database, built from a file instead of a pipe — for Windows.

    Feeding the FASTA into makeblastdb's standard input works on Linux and
    macOS. On Windows the same call came back as "BLAST options error: Please
    provide a database name using -out", although -out was there and not empty:
    that message appears when makeblastdb sees no name at all, so something
    between the program and makeblastdb was eating arguments. With a file there
    is nothing to eat: makeblastdb opens it by itself. It costs the room for the
    unpacked FASTA for the time of the build (about 0.5 GB for RNA, a few GB for
    a genome), which is checked first and given back afterwards.
    """
    tmp = out_base + ".input.fna"
    os.makedirs(os.path.dirname(tmp) or ".", exist_ok=True)
    need = max(os.path.getsize(fasta_gz) * 4, 200 * 1024 * 1024) / 1e9
    free = disk_free_gb(os.path.dirname(tmp) or ".")
    if 0 <= free < need:
        raise RuntimeError(f"Za mało miejsca na dysku: trzeba ok. {need:.1f} GB na "
                           f"rozpakowany plik, wolne {free:.1f} GB")
    name = os.path.basename(out_base)
    try:
        total = os.path.getsize(fasta_gz) or 1
        with open(fasta_gz, "rb") as raw, open(tmp, "wb") as dst:
            src = gzip.GzipFile(fileobj=raw) if fasta_gz.endswith(".gz") else raw
            while True:
                if cancel is not None and cancel.is_set():
                    raise CancelledError("przerwano budowę bazy BLAST")
                chunk = src.read(1 << 22)
                if not chunk:
                    break
                dst.write(chunk)
                _say(cb, f"Przygotowuję plik dla bazy {name} …",
                     min(raw.tell() / total * 0.5, 0.5))
        from gyracore_primer.system import blast
        where, db_name = blast.local(out_base)
        cmd = ["makeblastdb", "-in", os.path.basename(tmp), "-dbtype", "nucl",
               "-parse_seqids", "-title", blast.safe_title(title),
               "-out", db_name, "-max_file_sz", "2GB"]
        _say(cb, f"Buduję bazę BLAST {name} …", 0.5)
        r = proc.run(cmd, capture_output=True, text=True, cwd=where or None)
        if r.returncode != 0:
            err = ((r.stderr or "") + (r.stdout or "")).strip()
            raise RuntimeError("makeblastdb: " + (err[-300:] or f"kod wyjścia {r.returncode}")
                               + "\npolecenie: " + " ".join(cmd))
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass
    _say(cb, f"Baza BLAST gotowa: {out_base}", 1.0)
    return out_base


def build_blast_db(fasta_gz: str, out_base: str, title: str, cb: Progress = None,
                   cancel=None) -> str:
    """makeblastdb -parse_seqids z pliku FASTA (.gz czytany strumieniowo)."""
    if not shutil.which("makeblastdb"):
        raise RuntimeError("Brak programu makeblastdb (sudo apt install ncbi-blast+)")
    os.makedirs(os.path.dirname(out_base) or ".", exist_ok=True)
    # Every argument has to be a non-empty string: an empty one for -out or
    # -title used to reach makeblastdb and come back as "BLAST options error",
    # with nothing in the message saying which argument was wrong.
    out_base = (out_base or "").strip()
    if not out_base:
        raise RuntimeError("makeblastdb: nie podano, gdzie zapisać bazę (pusta ścieżka)")
    title = (title or "").strip() or os.path.basename(out_base)
    if sys.platform == "win32":
        return _build_blast_db_via_file(fasta_gz, out_base, title, cb, cancel)
    cmd = ["makeblastdb", "-in", "-", "-dbtype", "nucl", "-parse_seqids",
           "-title", title, "-out", out_base, "-max_file_sz", "2GB"]
    _say(cb, f"Buduję bazę BLAST {os.path.basename(out_base)} …", None)
    # The FASTA data is streamed into makeblastdb's stdin. The program's messages go
    # to a temporary file (with no risk of blocking the pipe). We do not use
    # communicate() after closing stdin by hand — in Python 3.12 that ends with
    # "ValueError: flush of closed file".
    import tempfile
    errf = tempfile.TemporaryFile()
    child = proc.popen(cmd, stdin=proc.PIPE, stdout=proc.DEVNULL, stderr=errf)
    total = os.path.getsize(fasta_gz) or 1
    broken = False
    try:
        with open(fasta_gz, "rb") as raw:
            src = gzip.GzipFile(fileobj=raw) if fasta_gz.endswith(".gz") else raw
            while True:
                if cancel is not None and cancel.is_set():
                    child.kill()
                    child.wait()
                    raise CancelledError("przerwano budowę bazy BLAST")
                chunk = src.read(1 << 22)
                if not chunk:
                    break
                try:
                    child.stdin.write(chunk)
                except BrokenPipeError:          # makeblastdb finished earlier
                    broken = True
                    break
                _say(cb, f"Buduję bazę BLAST {os.path.basename(out_base)} …",
                     min(raw.tell() / total, 0.99))
    finally:
        try:
            child.stdin.close()
        except (BrokenPipeError, OSError, ValueError):
            pass
    rc = child.wait()
    errf.seek(0)
    err = errf.read().decode("utf-8", "replace")
    errf.close()
    if rc != 0 or broken:
        # The command goes into the message: an options error says nothing about
        # WHICH option, and without the command there is no way to tell from a
        # user's screenshot.
        raise RuntimeError("makeblastdb: " + (err.strip()[-300:] or f"kod wyjścia {rc}")
                           + "\npolecenie: " + " ".join(cmd))
    _say(cb, f"Baza BLAST gotowa: {out_base}", 1.0)
    return out_base


# ══════════════════════════════════════════════════════════════════════════════
#  WORKING OUT WHAT IS IN A FOLDER
# ══════════════════════════════════════════════════════════════════════════════
def scan_folder(folder: str, depth: int = 3) -> dict:
    """Looks in the folder for: the index, the GenBank RNA files, FASTA and the
    BLAST databases."""
    found = {"index": None, "gbff": [], "rna_fna": None, "genomic_fna": None, "gff": None,
             "rna_db": None, "genome_db": None, "other_db": []}
    if not folder or not os.path.isdir(folder):
        return found
    base_depth = folder.rstrip(os.sep).count(os.sep)
    for root, dirs, files in os.walk(folder):
        if root.count(os.sep) - base_depth >= depth:
            dirs[:] = []
        if os.path.normpath(root) == os.path.normpath(folder):
            for od in (ORG_DIR, LEGACY_ORG_DIR):   # data of other organisms
                if od in dirs:
                    dirs.remove(od)
        for f in files:
            p = os.path.join(root, f)
            low = f.lower()
            if f == INDEX_NAME and not found["index"]:
                found["index"] = p
            elif re.search(r"\.(gbff|gbk|gb)(\.gz)?$", low) and "rna" in low:
                found["gbff"].append(p)
            elif re.search(r"rna\.(fna|fa|fasta)(\.gz)?$", low) and not found["rna_fna"]:
                found["rna_fna"] = p
            elif re.search(r"genomic\.(fna|fa|fasta)(\.gz)?$", low) and not found["genomic_fna"]:
                found["genomic_fna"] = p
            elif re.search(r"\.gff3?(\.gz)?$", low) and not found["gff"]:
                found["gff"] = p
            elif low.endswith((".nal", ".nin")) and not re.search(r"\.\d\d\.nin$", low):
                db = p[:-4]
                if db in found["other_db"] or db in (found["rna_db"], found["genome_db"]):
                    continue
                name = os.path.basename(db).lower()
                if "genom" in name and not found["genome_db"]:
                    found["genome_db"] = db
                elif "rna" in name and not found["rna_db"]:
                    found["rna_db"] = db
                else:
                    found["other_db"].append(db)
    found["gbff"].sort()
    return found


def prepare_folder(folder: str, want_genome: bool, cb: Progress = None, cancel=None,
                   download_missing: bool = True, org: Optional[dict] = None) -> dict:
    """Completes an organism folder: downloads the missing files (when
    download_missing), builds the index and the BLAST databases. Returns the
    result of scan_folder afterwards."""
    o = _org(org)
    if o.get("source") == "custom":              # a custom organism from the user's files
        from gyracore_primer.data import custom
        return custom.prepare(folder, o, want_genome, cb, cancel)
    if o.get("source") == "ensembl":             # Ensembl / Ensembl Genomes
        from gyracore_primer.data import ensembl
        return ensembl.prepare(folder, o, want_genome, cb, cancel, download_missing)
    if o.get("kind") == "genome_gff":            # bakterie / wirusy: genom + GFF z RefSeq
        return _prepare_genome_gff(folder, o, want_genome, cb, cancel, download_missing)
    U = o["urls"]
    name = lambda k: os.path.basename(U[k])                 # noqa: E731
    label = f"{o['name']} {o.get('assembly_name', '')}".strip()
    os.makedirs(folder, exist_ok=True)
    st = Stages(cb, [("pobieranie danych GenBank RNA", 45), ("budowa indeksu transkryptów", 15),
                     ("struktura egzonów", 5), ("baza BLAST RNA", 35)]
                + ([("baza BLAST genomowa", 150)] if want_genome else [])
                + [("metryczka danych (SHA-256)", 6)])
    f = scan_folder(folder)
    # 1) indeks sekwencji
    cb = st.start(0)
    # an index without the CDS position (from before 2.1.0) is rebuilt from the
    # downloaded files —
    # without the CDS there is no way to design cloning primers
    stale_cds = bool(f["index"]) and cds_outdated(f["index"])
    if stale_cds and (f["gbff"] or download_missing):
        _say(cb, "Indeks bez położenia ORF (CDS) — buduję od nowa", None)
    if not f["index"] or (stale_cds and (f["gbff"] or download_missing)):
        gb = f["gbff"]
        if not gb:
            if not download_missing:
                raise RuntimeError("W folderze nie ma plików GenBank RNA (*rna.gbff.gz)")
            gb = download_rna_gbff(sources_folder(folder), cb, cancel, o)
        cb = st.start(1)
        build_index(gb, index_path(folder), cb, cancel, organism=o["name"],
                    version=o.get("release", ""))
    # 1b) the exon structure from the GFF, when the GenBank RNA does not hold it
    cb = st.start(2)
    f = scan_folder(folder)
    if f["index"] and (index_needs_gff(f["index"])
                       or (gff_outdated(f["index"]) and (f["gff"] or download_missing))):
        gff = f["gff"]
        if not gff:
            if not download_missing:
                raise RuntimeError("Indeks nie ma struktury egzonów, a w folderze nie ma "
                                   f"{name('genomic_gff')}")
            gff = download(U["genomic_gff"], os.path.join(sources_folder(folder), name("genomic_gff")),
                           cb, cancel)
        build_gff_exons(gff, f["index"], cb, cancel)
    # 2) baza BLAST RNA
    cb = st.start(3)
    f = scan_folder(folder)
    if not f["rna_db"]:
        fna = f["rna_fna"]
        if not fna:
            if not download_missing:
                raise RuntimeError(f"W folderze nie ma {name('rna_fna')}")
            fna = download(U["rna_fna"], os.path.join(sources_folder(folder), name("rna_fna")),
                           cb, cancel)
        build_blast_db(fna, blast_db_path(folder, o),
                       f"RefSeq RNA {label} (GyraCore)", cb, cancel)
    # 3) opcjonalnie genom
    if want_genome:
        cb = st.start(4)
    f = scan_folder(folder)
    if want_genome and not f["genome_db"]:
        fna = f["genomic_fna"]
        if not fna:
            if not download_missing:
                raise RuntimeError(f"W folderze nie ma {name('genomic_fna')}")
            fna = download(U["genomic_fna"], os.path.join(sources_folder(folder),
                                                          name("genomic_fna")), cb, cancel)
        build_blast_db(fna, blast_db_path(folder, o, True),
                       f"{label} genomic (GyraCore)", cb, cancel)
    try:
        from gyracore_primer.data import provenance
        provenance.record(folder, o, st.start(len(st.names) - 1),
                             sources_dir=sources_folder(folder))
    except Exception as e:                                   # noqa: BLE001
        _say(cb, f"Metryczka danych: {e}", None)
    st.done()
    return scan_folder(folder)


def _prepare_genome_gff(folder: str, o: dict, want_genome: bool, cb: Progress = None,
                        cancel=None, download_missing: bool = True) -> dict:
    """An organism from RefSeq with no transcript file (bacteria, archaea,
    viruses): the genome and the GFF3 annotation → transcripts assembled from
    the genome (gene → CDS / exons). The genomic database is always built —
    genomes are small, and for intronless genes it is the only test of other
    binding sites in the genome (paralogues, copies)."""
    from gyracore_primer.data import custom
    from gyracore_primer.data import provenance
    U = o["urls"]
    src = sources_folder(folder)
    os.makedirs(src, exist_ok=True)
    st = Stages(cb, [("pobieranie genomu i adnotacji", 40), ("transkrypty z genomu", 15),
                     ("baza BLAST RNA", 15), ("baza BLAST genomowa", 25),
                     ("metryczka danych (SHA-256)", 5)])

    def get(key, scb):
        path = os.path.join(src, os.path.basename(U[key]))
        if os.path.isfile(path):
            return path
        if not download_missing:
            raise RuntimeError(f"W folderze nie ma {os.path.basename(U[key])}")
        return download(U[key], path, scb, cancel)
    scb = st.start(0)
    fna = get("genomic_fna", lambda m, fr: scb(m, None if fr is None else fr * 0.8))
    gff = get("genomic_gff", lambda m, fr: scb(m, None if fr is None else 0.8 + fr * 0.2))
    f = scan_folder(folder)
    if not f["index"] or not os.path.isfile(os.path.join(folder, custom.RNA_FASTA)):
        custom.build_from_genome(fna, gff, folder, o["name"], st.start(1), cancel)
        for old in _db_files(blast_db_path(folder, o)):
            try:
                os.remove(old)
            except OSError:
                pass
    cb3 = st.start(2)
    f = scan_folder(folder)
    if not f["rna_db"]:
        build_blast_db(os.path.join(folder, custom.RNA_FASTA),
                       blast_db_path(folder, o),
                       f"RefSeq genes {o['name']} {o.get('assembly_name', '')} (GyraCore)",
                       cb3, cancel)
    cb4 = st.start(3)
    f = scan_folder(folder)
    if not f["genome_db"] and (want_genome or o.get("intronless")
                               or os.path.getsize(fna) < 200e6):
        build_blast_db(fna, blast_db_path(folder, o, True),
                       f"{o['name']} {o.get('assembly_name', '')} genomic (GyraCore)",
                       cb4, cancel)
    try:
        provenance.record(folder, o, st.start(4), sources_dir=src)
    except Exception as e:                                   # noqa: BLE001
        _say(cb, f"Metryczka danych: {e}", None)
    st.done()
    return scan_folder(folder)


def blast_only(folder: str, genome: bool, cb: Progress = None, cancel=None,
               org: Optional[dict] = None) -> dict:
    """Only the BLAST database (RNA or genomic) of an organism: from a file in the
    folder or after downloading the FASTA from NCBI."""
    o = _org(org)
    if o.get("source") == "custom":
        from gyracore_primer.data import custom
        return custom.blast_only(folder, o, genome, cb, cancel)
    if o.get("source") == "ensembl":
        from gyracore_primer.data import ensembl
        return ensembl.blast_only(folder, o, genome, cb, cancel)
    if o.get("kind") == "genome_gff":
        return _prepare_genome_gff(folder, o, genome, cb, cancel)
    key = "genomic_fna" if genome else "rna_fna"
    url = o["urls"][key]
    st = Stages(cb, [("pobieranie FASTA", 50), ("budowa bazy BLAST", 50)])
    f = scan_folder(folder)
    src = f.get(key) or download(url, os.path.join(sources_folder(folder), os.path.basename(url)),
                                 st.start(0), cancel)
    build_blast_db(src, blast_db_path(folder, o, genome),
                   f"{o['name']} {o.get('assembly_name', '')} (GyraCore)", st.start(1), cancel)
    try:
        from gyracore_primer.data import provenance
        provenance.record(folder, o, sources_dir=sources_folder(folder))
    except Exception as e:                                   # noqa: BLE001
        # The data is ready, but without the record the report will give neither the
        # release nor the SHA-256 sums — the user has to know, because this is their
        # record for a publication.
        _say(cb, f"uwaga: nie zapisałam metryczki danych ({e}) — raport nie poda "
                 f"wydania ani sum kontrolnych")
    st.done()
    return scan_folder(folder)


def disk_free_gb(path: str) -> float:
    p = path
    while p and not os.path.exists(p):
        p = os.path.dirname(p)
    try:
        return shutil.disk_usage(p or ".").free / 1e9
    except OSError:
        return -1.0


# ══════════════════════════════════════════════════════════════════════════════
#  THE STATE OF THE DATA (for the "Data and databases" page)
# ══════════════════════════════════════════════════════════════════════════════
def _size_mb(paths) -> float:
    return round(sum(os.path.getsize(p) for p in paths if os.path.isfile(p)) / 1e6, 1)


def _db_files(db: str) -> List[str]:
    import glob
    return sorted(set(glob.glob(glob.escape(db) + ".*")))


def data_status(index: str = "", rna_db: str = "", genome_db: str = "",
                folder: str = "", organism: str = "") -> dict:
    """What is actually on disk: the index, the BLAST databases, the source
    files."""
    items = []
    # indeks sekwencji
    if index and os.path.isfile(index):
        try:
            db = LocalRefSeq(index)
            meta = db.info()
            n = int(meta.get("records", 0) or 0)
            total, withx = db.exon_coverage()
            pct = 100.0 * withx / total if total else 0.0
            idx_org = meta.get("organism", "")
            wrong_org = bool(organism and idx_org and idx_org != organism)
            src = meta.get("source", "")
            # a transcriptome with no genome — there is nowhere to get the exon boundaries
            # from (not an error)
            no_exons_ok = src == "custom-transcriptome"
            ok = n > 0 and (pct >= 50 or no_exons_ok or src in ("custom-genome", "ensembl")) \
                and not wrong_org
            if src.startswith("custom"):
                multi = int(meta.get("multi_exon", 0) or 0)
                det = ((f"INNY ORGANIZM: {idx_org} — " if wrong_org else "")
                       + f"{n:,} transkryptów · " + (
                           "transkryptom bez granic egzonów — brak ochrony przed gDNA"
                           if no_exons_ok else
                           f"z genomu i adnotacji ({meta.get('format', '').upper()}) · "
                           f"wieloegzonowych: {multi:,}")
                       + f" · zbudowano {meta.get('built', '?')}").replace(",", " ")
            else:
                det = ((f"INNY ORGANIZM: {idx_org} — " if wrong_org else "")
                       + f"{n:,} transkryptów · ze strukturą egzonów: {withx:,} ({pct:.0f}%)"
                       + (" z GFF" if db.has_gff() else "")
                       + f" · zbudowano {meta.get('built', '?')}").replace(",", " ")
            if ok and not src.startswith("custom") and gff_outdated(index):
                ok = False
                det += (" · struktura egzonów do odświeżenia (część transkryptów z ogonem "
                        "poly(A) była bez egzonów) — kliknij „Pobierz / uzupełnij w wybranym "
                        "folderze” (ok. 1–2 min)")
            elif ok and cds_outdated(index):
                det += (" · bez położenia ORF (CDS) — strona „Klonowanie” potrzebuje "
                        "odświeżenia: kliknij „Pobierz / uzupełnij w wybranym folderze” "
                        "(ok. 2–3 min, bez ponownego pobierania)")
            elif not ok and n > 0 and not src.startswith("custom"):
                det += (" · BRAK struktury egzonów — kliknij „Pobierz / uzupełnij w wybranym "
                        "folderze” (pobierze adnotację GFF, ok. 60 MB)")
            items.append({"key": "index", "label": "Indeks sekwencji" if src else
                          "Indeks sekwencji RefSeq", "ok": ok,
                          "required": True, "path": index, "size_mb": _size_mb([index]),
                          "detail": det})
        except Exception as e:                               # noqa: BLE001
            items.append({"key": "index", "label": "Indeks sekwencji RefSeq", "ok": False,
                          "required": True, "path": index, "size_mb": _size_mb([index]),
                          "detail": f"plik uszkodzony lub niekompletny: {e}"})
    else:
        items.append({"key": "index", "label": "Indeks sekwencji RefSeq", "ok": False,
                      "required": True, "path": index or "", "size_mb": 0,
                      "detail": "brak — pobierz dane organizmu"})
    # bazy BLAST
    for key, label, db, req in (("rna_db", "Baza BLAST RNA", rna_db, True),
                                ("genome_db", "Baza BLAST genomowa", genome_db, False)):
        if db and blast_db_exists(db):
            inf = blast_db_info(db)
            seqids = blast_db_has_seqids(db) if inf else False
            ok = bool(inf and inf.get("sequences")) and seqids
            if inf is None:
                det = "baza nieczytelna dla blastdbcmd"
            else:
                det = (f"{inf.get('sequences') or 0:,} sekwencji · "
                       f"{(inf.get('bases') or 0) / 1e9:.2f} Gb").replace(",", " ")
                if not seqids:
                    det += " · BRAK akcesji (-parse_seqids) — zbuduj ponownie"
            items.append({"key": key, "label": label, "ok": ok, "required": req, "path": db,
                          "size_mb": _size_mb(_db_files(db)), "detail": det})
        else:
            items.append({"key": key, "label": label, "ok": False, "required": req,
                          "path": db or "", "size_mb": 0,
                          "detail": "brak" + ("" if req else " (opcjonalna)")})
    # the source files and unfinished downloads
    files = []
    if folder and os.path.isdir(folder):
        for root, dirs, fs in os.walk(folder):
            if os.path.normpath(root) == os.path.normpath(folder):
                for od in (ORG_DIR, LEGACY_ORG_DIR):
                    if od in dirs:
                        dirs.remove(od)
            if os.path.basename(root) == "blast":
                dirs[:] = []
                continue
            for f in fs:
                if re.search(r"\.(gz|part|fna|gbff)$", f):
                    p = os.path.join(root, f)
                    files.append({"name": os.path.relpath(p, folder),
                                  "size_mb": _size_mb([p]), "partial": f.endswith(".part")})
    return {"items": items, "files": sorted(files, key=lambda x: x["name"]),
            "folder": folder, "free_gb": round(disk_free_gb(folder or "."), 1),
            "checked": time.strftime("%H:%M:%S")}
