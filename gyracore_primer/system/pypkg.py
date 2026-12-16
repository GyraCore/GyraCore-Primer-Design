# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""Optional Python packages for the copy installed from a package (.exe / AppImage).

The installed copy carries its own Python and has no pip, so until now an
optional package it does not ship - ViennaRNA - could only be had by running the
program from source. That is not an answer for someone who installed the
program with a wizard.

A wheel is a zip file. The program downloads the one built for exactly its own
Python and system, checks its SHA-256 against what the index says, and unpacks
it into the user's own folder (HOME/packages), which is then added to the import
path at start. No administrator rights, nothing written into the program's own
folder - the same way BLAST+ is installed.

This is not redistribution: the user gets the package from its own index, onto
their own computer. The program carries nothing of it. That is why ViennaRNA,
whose licence forbids passing IT on for a fee while the GPL grants everyone the
right to pass THIS program on for a fee, can be installed this way but cannot
travel inside the package.
"""
from __future__ import annotations

import hashlib
import importlib
import io
import json
import os
import sys
import sysconfig
import urllib.parse
import urllib.request
import zipfile
from typing import Callable, Dict, List, Optional, Tuple

from gyracore_primer.paths import HOME

#: where the packages the user adds themselves land (not in the program's folder,
#: which is read-only in an installed copy)
TARGET = os.path.join(HOME, "packages")

#: the index the wheels come from, and the host that serves the files
INDEX = "https://pypi.org/pypi/{name}/json"
FILE_HOSTS = ("files.pythonhosted.org",)

Progress = Optional[Callable[[str, Optional[float]], None]]


def _say(cb: Progress, text: str, frac: Optional[float]) -> None:
    if cb is not None:
        cb(text, frac)


def enable() -> str:
    """Puts the user's own package folder on the import path. Returns the path
    used, or "" when there is nothing there yet."""
    if os.path.isdir(TARGET):
        if TARGET not in sys.path:
            sys.path.insert(0, TARGET)
            # a folder that did not exist when the program started is invisible to
            # the import machinery until its caches are dropped
            importlib.invalidate_caches()
        return TARGET
    return ""


def installed(module: str) -> bool:
    """Is this module in the user's own package folder?"""
    if not os.path.isdir(TARGET):
        return False
    for name in (module, module + ".py"):
        if os.path.exists(os.path.join(TARGET, name)):
            return True
    return any(f.startswith(module + ".") and f.endswith((".so", ".pyd"))
               for f in os.listdir(TARGET))


def _tags() -> Tuple[str, List[str]]:
    """(the Python tag, the platform tags that fit this system, best first)."""
    py = f"cp{sys.version_info.major}{sys.version_info.minor}"
    machine = sysconfig.get_platform().replace("-", "_").replace(".", "_")
    if sys.platform == "win32":
        return py, ["win_amd64" if "amd64" in machine or "64" in machine else "win32"]
    if sys.platform == "darwin":
        return py, ["macosx"]
    arm = "aarch64" in machine or "arm64" in machine
    want = "aarch64" if arm else "x86_64"
    # manylinux first: it is what an ordinary distribution runs; musl only after
    return py, [f"manylinux_{want}", f"musllinux_1_2_{want}"]


def _fits(filename: str, py: str, plat: str) -> bool:
    if not filename.endswith(".whl") or py not in filename:
        return False
    if plat.startswith("manylinux"):
        want = plat.split("_")[-1]
        return "manylinux" in filename and filename.endswith(f"_{want}.whl")
    if plat == "macosx":
        return "macosx" in filename
    return filename.endswith(f"-{plat}.whl")


def choose(name: str, timeout: int = 30) -> Dict:
    """The wheel from the index built for exactly this Python and this system.

    Raises RuntimeError when there is none - better than installing something
    that will not import.
    """
    with urllib.request.urlopen(INDEX.format(name=name), timeout=timeout) as fh:
        data = json.load(fh)
    py, plats = _tags()
    files = data.get("urls") or []
    for plat in plats:
        for f in files:
            if _fits(f.get("filename", ""), py, plat):
                host = urllib.parse.urlsplit(f["url"]).hostname or ""
                if host not in FILE_HOSTS:
                    continue
                return {"name": name, "version": data["info"]["version"],
                        "filename": f["filename"], "url": f["url"],
                        "sha256": (f.get("digests") or {}).get("sha256", ""),
                        "size": f.get("size") or 0}
    raise RuntimeError(f"{name}: brak wersji zbudowanej dla tego Pythona "
                       f"({py}) i systemu ({', '.join(plats)})")


def install(name: str, cb: Progress = None, timeout: int = 60) -> str:
    """Downloads the wheel, checks its checksum and unpacks it into TARGET.

    Returns the version that was installed.
    """
    _say(cb, f"Szukam {name} …", None)
    w = choose(name)
    if not w["sha256"]:
        raise RuntimeError(f"{name}: indeks nie podaje sumy kontrolnej — nie pobieram")
    total = w["size"] or 1
    buf = io.BytesIO()
    sha = hashlib.sha256()
    _say(cb, f"Pobieram {w['filename']} …", 0.0)
    with urllib.request.urlopen(w["url"], timeout=timeout) as fh:
        while True:
            chunk = fh.read(1 << 18)
            if not chunk:
                break
            buf.write(chunk)
            sha.update(chunk)
            _say(cb, f"Pobieram {w['filename']} …", min(buf.tell() / total, 0.99))
    if sha.hexdigest() != w["sha256"]:
        raise RuntimeError(f"{name}: suma kontrolna się nie zgadza — plik odrzucony")
    _say(cb, f"Rozpakowuję {name} …", 0.99)
    os.makedirs(TARGET, exist_ok=True)
    buf.seek(0)
    with zipfile.ZipFile(buf) as z:
        for member in z.namelist():
            # a zip can carry paths leading outside the folder it is unpacked into
            dest = os.path.realpath(os.path.join(TARGET, member))
            if not dest.startswith(os.path.realpath(TARGET) + os.sep):
                raise RuntimeError(f"{name}: plik poza folderem docelowym ({member})")
        z.extractall(TARGET)
    enable()
    _say(cb, f"{name} {w['version']} gotowe", 1.0)
    return w["version"]
