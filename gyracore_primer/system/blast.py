# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""
gyracore_primer/system/blast.py — the BLAST+ tools without a system install.

The program needs three programs from the NCBI BLAST+ package: blastn,
makeblastdb and blastdbcmd. This module looks for them (the user's setting →
PATH → the program's own folder → the usual install locations) and — when they
are not there — downloads the official NCBI package for this system and unpacks
it in the user's folder. It needs no administrator rights and works the same way
on Windows and on Linux.

The folder it finds is prepended to PATH (`ensure_path`), so the rest of the
program calls `blastn` just as before.

BLAST+ is a work of the US government in the public domain (see the LICENSE in
the NCBI package); the program does not redistribute it — it downloads it from
the NCBI server [66].
"""

import hashlib
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import time
import urllib.request
from typing import Callable, List, Optional, Tuple

TOOLS = ("blastn", "makeblastdb", "blastdbcmd")
BASE = "https://ftp.ncbi.nlm.nih.gov/blast/executables/blast+/LATEST/"
IS_WIN = sys.platform == "win32"
_ADDED: List[str] = []                     # foldery dopisane do PATH w tym procesie


def exe(name: str) -> str:
    return name + ".exe" if IS_WIN else name


def default_dir() -> str:
    """Where the program installs BLAST+ for the user (no administrator)."""
    if IS_WIN:
        base = os.environ.get("LOCALAPPDATA") or os.path.join(
            os.path.expanduser("~"), "AppData", "Local")
        return os.path.join(base, "GyraCore Primer Design", "blast")
    return os.path.join(os.path.expanduser("~"), ".local", "share",
                        "gyracore-primer", "blast")


def _system_dirs() -> List[str]:
    """Typowe miejsca instalacji BLAST+ poza PATH."""
    out: List[str] = []
    if IS_WIN:
        import glob
        for root in (os.environ.get("ProgramFiles", r"C:\Program Files"),
                     os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")):
            out += sorted(glob.glob(os.path.join(root, "NCBI", "blast-*", "bin")), reverse=True)
    else:
        out += ["/usr/bin", "/usr/local/bin", "/opt/ncbi-blast/bin"]
    return out


def _has_tools(d: str) -> bool:
    return bool(d) and all(os.path.isfile(os.path.join(d, exe(t))) for t in TOOLS)


def _unpacked_bin(root: str) -> str:
    """Folder bin w rozpakowanej paczce (ncbi-blast-2.17.0+/bin)."""
    if _has_tools(root):
        return root
    if _has_tools(os.path.join(root, "bin")):
        return os.path.join(root, "bin")
    try:
        for sub in sorted(os.listdir(root), reverse=True):
            cand = os.path.join(root, sub, "bin")
            if _has_tools(cand):
                return cand
    except OSError:
        pass
    return ""


def find_dir(cfg: Optional[dict] = None) -> str:
    """Folder z blastn/makeblastdb/blastdbcmd albo „”."""
    cfg = cfg or {}
    user = (cfg.get("blast_bin") or "").strip()
    for d in [user, _unpacked_bin(user) if user else ""]:
        if _has_tools(d):
            return d
    found = [os.path.dirname(p) for p in (shutil.which(t) for t in TOOLS) if p]
    if len(found) == len(TOOLS) and len(set(found)) == 1:
        return found[0]
    d = _unpacked_bin(default_dir())
    if _has_tools(d):
        return d
    for d in _system_dirs():
        if _has_tools(d):
            return d
    return ""


def ensure_path(cfg: Optional[dict] = None) -> str:
    """Prepends the BLAST+ folder to this process's PATH. Returns the folder."""
    d = find_dir(cfg)
    if d and d not in _ADDED:
        parts = os.environ.get("PATH", "").split(os.pathsep)
        if d not in parts:
            os.environ["PATH"] = d + os.pathsep + os.environ.get("PATH", "")
        _ADDED.append(d)
    return d


def version(d: str = "") -> str:
    d = d or find_dir()
    if not d:
        return ""
    try:
        r = subprocess.run([os.path.join(d, exe("blastn")), "-version"],
                           capture_output=True, text=True, timeout=30)
        m = re.search(r"(\d+\.\d+\.\d+\+?)", r.stdout)
        return m.group(1) if m else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def status(cfg: Optional[dict] = None) -> dict:
    d = find_dir(cfg)
    return {"dir": d, "ok": bool(d), "version": version(d) if d else "",
            "missing": [] if d else [t for t in TOOLS if not shutil.which(t)]}


# ── pobranie oficjalnej paczki NCBI ─────────────────────────────────────────
def _platform_tag() -> str:
    m = (platform.machine() or "").lower()
    if IS_WIN:
        return "x64-win64"
    if sys.platform == "darwin":
        return "aarch64-macosx" if m in ("arm64", "aarch64") else "x64-macosx"
    if m in ("aarch64", "arm64"):
        return "aarch64-linux"
    return "x64-linux"


def latest_archive(timeout: float = 60.0) -> Tuple[str, str, str]:
    """(the file name, the package address, the md5 address) for this system."""
    tag = _platform_tag()
    req = urllib.request.Request(BASE, headers={"User-Agent": "GyraCore-PrimerDesign"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        html = r.read().decode("utf-8", "replace")
    names = sorted(set(re.findall(r"ncbi-blast-[0-9.]+\+-" + re.escape(tag) + r"\.tar\.gz",
                                  html)), reverse=True)
    if not names:
        raise RuntimeError(f"na serwerze NCBI nie ma paczki BLAST+ dla tego systemu ({tag}) — "
                           "zainstaluj BLAST+ ręcznie i wskaż folder w „Środowisku”")
    return names[0], BASE + names[0], BASE + names[0] + ".md5"


def _md5(path: str, cancel=None) -> str:
    h = hashlib.md5()                                        # noqa: S324 - suma od NCBI
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            if cancel is not None and cancel.is_set():
                raise RuntimeError("przerwano")
            h.update(chunk)
    return h.hexdigest()


def _safe_extract(tar: tarfile.TarFile, dest: str) -> None:
    """Rozpakowanie bez wychodzenia poza folder docelowy."""
    base = os.path.realpath(dest)
    members = []
    for m in tar.getmembers():
        target = os.path.realpath(os.path.join(dest, m.name))
        if not (target == base or target.startswith(base + os.sep)):
            raise RuntimeError(f"paczka zawiera ścieżkę poza folderem: {m.name}")
        if m.issym() or m.islnk():
            link = os.path.realpath(os.path.join(os.path.dirname(target), m.linkname))
            if not (link == base or link.startswith(base + os.sep)):
                raise RuntimeError(f"paczka zawiera dowiązanie poza folderem: {m.name}")
        members.append(m)
    try:
        tar.extractall(dest, members=members, filter="data")   # Python ≥ 3.12
    except TypeError:
        tar.extractall(dest, members=members)                  # noqa: S202 - checked above


def install(cb: Optional[Callable[[str, Optional[float]], None]] = None, cancel=None,
            dest: str = "", keep_archive: bool = False) -> str:
    """Downloads the BLAST+ package from the NCBI server, checks the md5 sum and
    unpacks it. Returns the folder with the programs (to store in the
    settings)."""
    from gyracore_primer.data import datasets
    dest = dest or default_dir()
    os.makedirs(dest, exist_ok=True)

    def say(msg, frac=None):
        if cb:
            cb(msg, frac)
    name, url, md5url = latest_archive()
    say(f"BLAST+: pobieram {name} z serwera NCBI", 0.0)
    arch = os.path.join(dest, name)
    # the sum of the BLAST+ package is checked below from a separate .md5 file, so
    # we do not ask
    # katalogu o md5checksums.txt (NCBI go tam nie publikuje)
    datasets.download(url, arch, cb, cancel, verify=False)
    say("BLAST+: sprawdzam sumę kontrolną", None)
    # The checksum is mandatory: the program promises it in the README and in the
    # installation description, so a package without a confirmed sum is not unpacked.
    want, last = "", ""
    for attempt in range(3):
        try:
            req = urllib.request.Request(md5url,
                                         headers={"User-Agent": "GyraCore-PrimerDesign"})
            with urllib.request.urlopen(req, timeout=60) as r:
                want = r.read().decode("ascii", "replace").split()[0].strip().lower()
            if want:
                break
            last = "plik z sumą kontrolną jest pusty"
        except Exception as e:                               # noqa: BLE001
            last = str(e)
        if attempt < 2:
            say(f"BLAST+: nie udało się pobrać sumy kontrolnej ({last}) — próbuję ponownie",
                None)
            time.sleep(2.0 * (attempt + 1))
    if not want:
        try:
            os.remove(arch)
        except OSError:
            pass
        raise RuntimeError(
            "nie udało się pobrać sumy kontrolnej paczki BLAST+ z serwera NCBI "
            f"({last}) — pobieranie przerwane, bo bez sumy nie sprawdzę, czy paczka "
            "przyszła w całości; spróbuj ponownie później")
    have = _md5(arch, cancel)
    if have != want:
        os.remove(arch)
        raise RuntimeError("suma kontrolna pobranej paczki BLAST+ się nie zgadza — "
                           "pobieranie przerwane (plik usunięty); spróbuj ponownie")
    say("BLAST+: suma kontrolna zgodna", None)
    say("BLAST+: rozpakowuję", None)
    with tarfile.open(arch, "r:gz") as tf:
        _safe_extract(tf, dest)
    if not keep_archive:
        try:
            os.remove(arch)
        except OSError:
            pass
    d = _unpacked_bin(dest)
    if not d:
        raise RuntimeError(f"w rozpakowanej paczce nie znalazłam programów BLAST+ ({dest})")
    if not IS_WIN:
        for t in TOOLS:
            p = os.path.join(d, t)
            try:
                os.chmod(p, os.stat(p).st_mode | 0o111)
            except OSError:
                pass
    _ADDED.clear()
    ensure_path({"blast_bin": d})
    say(f"BLAST+ gotowy: {d} (wersja {version(d) or '?'})", 1.0)
    return d

