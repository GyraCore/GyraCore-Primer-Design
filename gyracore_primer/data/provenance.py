# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""
gyracore_primer/data/provenance.py — the data record: where the sequences the
primers were designed on came from (for the methods section of a paper and for
reproducing the data).

Every version of an organism's data has a data_provenance.json file in its
folder: the source (NCBI RefSeq: the accession and name of the genome assembly,
the annotation release, the file addresses; a custom organism: the names and
paths of the user's files), the download date, the size and SHA-256 checksum of
every source file, the versions of the program and of BLAST+, the build date and
the number of transcripts.

The SHA-256 checksum makes it possible to confirm later that a file downloaded
again (or a copy of it) is exactly the same file, even once the original is gone.

A project gets a copy of the records of the versions it used (data_sources.json
in the project folder); the project report shows them under "Method and sources"
together with a ready sentence for the methods section.
"""

import datetime
import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess

from gyracore_primer.system import proc
from typing import List, Optional

PROV_NAME = "data_provenance.json"
PROJECT_NAME = "data_sources.json"
INDEX_NAME = "refseq_rna.sqlite"
SOURCE_EXT = re.compile(r"\.(gbff|gbk|gb|fna|fa|fasta|gff3?|gtf)(\.gz)?$", re.I)


def sha256(path: str, cb=None) -> str:
    h = hashlib.sha256()
    total = os.path.getsize(path) or 1
    done = 0
    with open(path, "rb") as fh:
        while True:
            b = fh.read(1 << 22)
            if not b:
                break
            h.update(b)
            done += len(b)
            if cb:
                cb(f"SHA-256: {os.path.basename(path)}", done / total)
    return h.hexdigest()


def _iso(ts: float) -> str:
    return datetime.datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M")


def load(folder: str) -> Optional[dict]:
    try:
        with open(os.path.join(folder, PROV_NAME), encoding="utf-8") as fh:
            d = json.load(fh)
        return d if isinstance(d, dict) else None
    except (OSError, ValueError, TypeError):
        return None


def _file_entry(path: str, role: str, url: str = "", old: Optional[dict] = None,
                cb=None, original: str = "") -> dict:
    st = os.stat(path)
    e = {"role": role, "name": os.path.basename(path), "path": path, "size": st.st_size,
         "modified": _iso(st.st_mtime)}
    if url:
        e["url"] = url
    if original:
        e["original_path"] = original
    # suma liczona raz: ten sam plik (rozmiar, data) — suma z poprzedniej metryczki
    if old and old.get("size") == st.st_size and old.get("modified") == e["modified"] \
            and old.get("sha256"):
        e["sha256"] = old["sha256"]
    else:
        e["sha256"] = sha256(path, cb)
    return e


def _index_meta(folder: str) -> dict:
    try:
        con = sqlite3.connect(f"file:{os.path.join(folder, INDEX_NAME)}?mode=ro", uri=True)
        meta = dict(con.execute("SELECT key, value FROM meta").fetchall())
        con.close()
        return meta
    except sqlite3.Error:
        return {}


def blast_version() -> str:
    exe = shutil.which("makeblastdb")
    if not exe:
        return ""
    try:
        out = proc.run([exe, "-version"], capture_output=True, text=True, timeout=30)
        m = re.search(r"(\d+\.\d+\.\d+\+?)", out.stdout)
        return m.group(1) if m else out.stdout.strip().splitlines()[0]
    except (OSError, subprocess.SubprocessError, IndexError):
        return ""


def _role(name: str) -> str:
    n = name.lower()
    if re.search(r"rna\.gbff|\.gbff|\.gbk|\.gb(\.gz)?$", n):
        return "transkrypty (GenBank)"
    if "rna.fna" in n or "rna_from" in n or ".cdna." in n or ".ncrna." in n:
        return "transkrypty (FASTA)"
    if ".dna.primary_assembly" in n or ".dna.toplevel" in n:
        return "genom (FASTA)"
    if re.search(r"\.(gff3?|gtf)(\.gz)?$", n):
        return "adnotacja genomu"
    if "genomic.fna" in n:
        return "genom (FASTA)"
    return "plik źródłowy"


def record(folder: str, org: dict, cb=None, sources_dir: str = "") -> dict:
    """Creates or refreshes the record of a data version in the folder, and
    returns it."""
    from gyracore_primer.data import organisms
    old = load(folder) or {}
    old_files = {f.get("path"): f for f in old.get("files") or []}
    old_by_name = {f.get("name"): f for f in old.get("files") or []}
    files: List[dict] = []
    custom = org.get("source") == "custom"
    urls = {os.path.basename(u): u for u in (org.get("urls") or {}).values() if u}
    seen = set()
    if custom:
        copies = os.path.join(folder, "sources")
        for role_key, role in (("genome", "genom (FASTA)"), ("annotation", "adnotacja genomu"),
                               ("transcripts", "transkrypty (FASTA)")):
            src = (org.get("files") or {}).get(role_key)
            if not src:
                continue
            cp = os.path.join(copies, os.path.basename(src))
            use = src if os.path.isfile(src) else (cp if os.path.isfile(cp) else "")
            if not use:
                f0 = old_by_name.get(os.path.basename(src))
                if f0:
                    files.append(dict(f0, missing=True))
                continue
            e = _file_entry(use, role, old=old_files.get(use) or old_by_name.get(
                os.path.basename(use)), cb=cb, original=src)
            e["copy_in_program"] = os.path.isfile(cp)
            files.append(e)
            seen.add(os.path.normpath(use))
    src_dir = sources_dir or os.path.join(folder, "sources")
    for d in (src_dir, folder):
        if not os.path.isdir(d):
            continue
        for n in sorted(os.listdir(d)):
            p = os.path.join(d, n)
            if not os.path.isfile(p) or not SOURCE_EXT.search(n) or n.endswith(".part"):
                continue
            if os.path.normpath(p) in seen or n == "transcripts_rna.fna":
                continue
            if custom and any(f["name"] == n for f in files):
                continue
            seen.add(os.path.normpath(p))
            files.append(_file_entry(p, _role(n), urls.get(n, ""),
                                     old=old_files.get(p) or old_by_name.get(n), cb=cb))
    meta = _index_meta(folder)
    rel = org.get("release") or ""
    unknown = rel.startswith("downloaded_") or rel in ("", "latest") or rel.startswith("current")
    rec = {
        "schema": 1,
        "data_version": organisms.data_version(org),
        "organism": org.get("name"), "taxid": org.get("taxid") or None,
        "source": "own files" if custom else ("Ensembl" if org.get("source") == "ensembl"
                                              else "NCBI RefSeq"),
        "assembly": org.get("assembly") or "", "assembly_name": org.get("assembly_name") or "",
        "release": rel, "release_date": org.get("release_date") or "",
        "kind": org.get("kind") or "", "intronless": bool(org.get("intronless")),
        "release_known": bool(custom or not unknown),
        "annotation_format": meta.get("format", ""),
        "files": files,
        "index_built": meta.get("built", ""),
        "transcripts": int(meta.get("records") or 0) or None,
        "blast_plus": blast_version() or old.get("blast_plus", ""),
        "recorded": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
    }
    try:
        from gyracore_primer.version import VERSION
        rec["gyracore"] = VERSION
    except ImportError:
        pass
    if custom and org.get("kind") == "transcriptome":
        rec["note"] = "transcriptome only — no exon boundaries"
    try:
        with open(os.path.join(folder, PROV_NAME), "w", encoding="utf-8") as fh:
            json.dump(rec, fh, ensure_ascii=False, indent=1)
    except OSError:
        pass
    return rec


# ══════════════════════════════════════════════════════════════════════════════
#  PROJEKT
# ══════════════════════════════════════════════════════════════════════════════
def project_root(outdir: str) -> str:
    try:
        from gyracore_primer.data import projects
        root = os.path.normpath(outdir)
        if projects.is_mode_dir(os.path.basename(root)):
            return os.path.dirname(root)
    except ImportError:
        pass
    return outdir


def load_project(outdir: str) -> List[dict]:
    try:
        with open(os.path.join(project_root(outdir), PROJECT_NAME), encoding="utf-8") as fh:
            d = json.load(fh)
        return d if isinstance(d, list) else []
    except (OSError, ValueError, TypeError):
        return []


def add_to_project(outdir: str, rec: dict, mode: str = "") -> None:
    """The record of the data version used, in the project folder
    (data_sources.json): one entry per data version, with the list of strategies
    and the dates of use."""
    lst = load_project(outdir)
    key = rec.get("data_version")
    cur = next((x for x in lst if x.get("data_version") == key), None)
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    if cur is None:
        cur = dict(rec)
        lst.append(cur)
    else:
        used, modes = cur.get("used", []), cur.get("modes", [])
        cur.clear()
        cur.update(rec, used=used, modes=modes)
    cur.setdefault("used", [])
    cur.setdefault("modes", [])
    cur["used"] = (cur["used"] + [now])[-20:]
    if mode and mode not in cur["modes"]:
        cur["modes"].append(mode)
    try:
        with open(os.path.join(project_root(outdir), PROJECT_NAME), "w",
                  encoding="utf-8") as fh:
            json.dump(lst, fh, ensure_ascii=False, indent=1)
    except OSError:
        pass


def method_sentence(rec: dict, en: bool = False) -> str:
    """Gotowe zdanie do metod publikacji."""
    org = rec.get("organism") or ""
    blast = rec.get("blast_plus") or ""
    files = [f for f in rec.get("files") or [] if f.get("sha256")]
    main = next((f for f in files if "GenBank" in f.get("role", "")), None) or \
        next((f for f in files if "transkrypty" in f.get("role", "")), None) or \
        (files[0] if files else None)
    sha = (f"; SHA-256 {main.get('name', '')}: {main['sha256'][:16]}…" if main else "")
    if rec.get("source") == "NCBI Entrez (online)":
        # projects computed before version 4.0.0, when the program took sequences
        # straight from NCBI; it no longer does, but old records must still describe
        return (f"Transcript sequences of {org} were retrieved online from NCBI RefSeq via "
                f"Entrez at design time ({rec.get('recorded', '')[:10]})." if en else
                f"Sekwencje transkryptów {org} pobrano online z NCBI RefSeq (Entrez) w chwili "
                f"projektowania ({rec.get('recorded', '')[:10]}).")
    if rec.get("source") == "own files":
        names = ", ".join(f.get("name", "") for f in rec.get("files") or [])
        ver = rec.get("assembly_name") or ""
        return (f"Transcript sequences of {org} were derived from user-supplied files "
                f"({ver}; {names}{sha}); specificity was checked with BLAST+ {blast} against "
                "the transcriptome built from the same files." if en else
                f"Sekwencje transkryptów {org} uzyskano z plików użytkownika ({ver}; {names}"
                f"{sha}); specyficzność sprawdzono programem BLAST+ {blast} względem "
                "transkryptomu zbudowanego z tych samych plików.")
    asm = f"{rec.get('assembly_name', '')} ({rec.get('assembly', '')})".strip().replace(" ()", "")
    if rec.get("kind") == "genome_gff":
        dl = (main or {}).get("modified", "")[:10]
        return (f"Gene sequences of {org} were derived from the NCBI RefSeq genome assembly {asm} "
                f"and its GFF3 annotation, downloaded {dl}{sha}; primer specificity was checked "
                f"with BLAST+ {blast} against all genes and the genome of the same assembly." if en
                else
                f"Sekwencje genów {org} uzyskano z genomu NCBI RefSeq {asm} i jego adnotacji "
                f"GFF3, pobranych {dl}{sha}; specyficzność starterów sprawdzono programem BLAST+ "
                f"{blast} względem wszystkich genów i genomu tego samego złożenia.")
    if rec.get("source") == "Ensembl":
        dl = (main or {}).get("modified", "")[:10]
        return (f"Transcript sequences: {rec.get('release', '')} (cDNA and ncRNA FASTA, GTF "
                f"annotation), genome assembly {asm} of {org}, downloaded {dl}{sha}; primer "
                f"specificity was checked with BLAST+ {blast} against the transcript set of the "
                "same release." if en else
                f"Sekwencje transkryptów: {rec.get('release', '')} (FASTA cDNA i ncRNA, adnotacja "
                f"GTF), złożenie genomu {asm}, {org}, pobrane {dl}{sha}; specyficzność starterów "
                f"sprawdzono programem BLAST+ {blast} względem zestawu transkryptów z tego samego "
                "wydania.")
    rel = rec.get("release") or ""
    dl = (main or {}).get("modified", "")[:10]
    if rec.get("release_known"):
        rtxt = (f"annotation release {rel}" if en else f"wydanie adnotacji {rel}")
    else:
        rtxt = (f"annotation current at download ({dl})" if en else
                f"adnotacja aktualna w dniu pobrania ({dl})")
    return (f"Transcript sequences: NCBI RefSeq, {rtxt}, genome assembly {asm} of {org}, "
            f"downloaded {dl}{sha}; primer specificity was checked with BLAST+ {blast} "
            "against the RefSeq RNA set of the same release." if en else
            f"Sekwencje transkryptów: NCBI RefSeq, {rtxt}, złożenie genomu {asm}, {org}, "
            f"pobrane {dl}{sha}; specyficzność starterów sprawdzono programem BLAST+ {blast} "
            "względem zestawu RNA RefSeq z tego samego wydania.")
