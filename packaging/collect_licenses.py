# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""Collects the full licence texts of the libraries that go into the package.

The Windows wizard and the AppImage carry libraries with them (primer3-py,
Biopython, NumPy, openpyxl, CustomTkinter, Pillow, Python itself with Tcl/Tk).
The MIT, BSD and similar licences require their text and the copyright notice to
be distributed together with the program, and the GPL licences require that it be
said where to get the source code. This script reads the licence texts from the
installed packages and writes them into one file, which we pack together with the
program.

    python packaging/collect_licenses.py            # -> docs/THIRD_PARTY_LICENSES_FULL.txt
"""
from __future__ import annotations

import importlib.metadata as md
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "THIRD_PARTY_LICENSES_FULL.txt")

#: package -> where to get its source code (required by the GPL licence for primer3-py;
#: for the rest simply honest information)
SOURCES = {
    "primer3-py": "https://github.com/libnano/primer3-py",
    "biopython": "https://github.com/biopython/biopython",
    "numpy": "https://github.com/numpy/numpy",
    "openpyxl": "https://foss.heptapod.net/openpyxl/openpyxl",
    "customtkinter": "https://github.com/TomSchimansky/CustomTkinter",
    "pillow": "https://github.com/python-pillow/Pillow",
    "certifi": "https://github.com/certifi/python-certifi",
    "truststore": "https://github.com/sethmlarson/truststore",
    "pyinstaller": "https://github.com/pyinstaller/pyinstaller",
}

#: "pyinstaller" is here because its bootloader (the small program that unpacks
#: and starts the rest) is compiled into the .exe file and into the AppImage
PACKAGES = ["primer3-py", "biopython", "numpy", "openpyxl", "customtkinter", "Pillow",
            "certifi", "truststore", "pyinstaller"]


def _license_texts(dist: md.Distribution) -> list[tuple[str, str]]:
    """The licence files bundled with the package (dist-info/licenses/... or LICENSE)."""
    out = []
    for f in dist.files or ():
        path = str(f).replace("\\", "/")
        name = os.path.basename(path)
        low = name.lower()
        in_lic_dir = "/licenses/" in path or "/license_files/" in path
        named = low.startswith(("license", "licence", "copying", "notice", "authors"))
        if not (in_lic_dir or (named and path.count("/") <= 1)):
            continue
        if low.endswith((".py", ".pyc", ".so", ".pyd", ".json", ".spdx")):
            continue
        try:
            text = dist.locate_file(f).read_text(encoding="utf-8", errors="replace")
        except (OSError, ValueError):
            continue
        if text and text.strip():
            out.append((path.split("/", 1)[-1], text.strip()))
    out.sort(key=lambda t: (t[0].count("/"), t[0]))
    return out[:12]


def collect() -> str:
    lines = [
        "Pełne teksty licencji bibliotek dołączonych do programu",
        "Full license texts of the libraries bundled with this program",
        "",
        "GyraCore Primer Design — GNU GPL v3.0 lub późniejsza (plik LICENSE).",
        "Kod źródłowy programu: https://github.com/GyraCore/GyraCore-Primer-Design",
        "",
        "Poniższe biblioteki nie są częścią programu — mają własnych autorów",
        "i własne licencje. Przy każdej podajemy, skąd wziąć jej kod źródłowy.",
        "=" * 78,
        "",
    ]
    for name in PACKAGES:
        try:
            dist = md.distribution(name)
        except md.PackageNotFoundError:
            lines += [f"[{name}] — nie było w środowisku budowania (nie dołączono)", ""]
            continue
        meta = dist.metadata
        lic = (meta.get("License-Expression") or meta.get("License") or "").strip()
        if not lic:
            lic = "; ".join(c.split("::")[-1].strip()
                            for c in (meta.get_all("Classifier") or [])
                            if c.startswith("License")) or "patrz tekst niżej"
        src = SOURCES.get(name.lower(), "")
        lines += ["=" * 78, f"{meta.get('Name', name)} {dist.version}",
                  f"Licencja / License: {lic}"]
        if src:
            lines.append(f"Kod źródłowy / Source code: {src}")
        lines.append("=" * 78)
        texts = _license_texts(dist)
        if texts:
            for fname, text in texts:
                lines += ["", f"--- {fname} ---", "", text, ""]
        else:
            lines += ["", "(pakiet nie dołącza pliku z tekstem licencji — tekst licencji",
                      " jest u autorów pakietu, pod adresem podanym wyżej)", ""]
    lines += [
        "=" * 78,
        "Części systemowe w paczce / System parts in the package",
        "=" * 78,
        "",
        f"Python {sys.version.split()[0]} — licencja PSF",
        "  https://docs.python.org/3/license.html",
        "Tcl/Tk (okna) — licencja w stylu BSD",
        "  https://github.com/tcltk/tcl/blob/main/license.terms",
        "OpenSSL (HTTPS w Pythonie) — Apache License 2.0",
        "  https://github.com/openssl/openssl/blob/master/LICENSE.txt",
        "OpenBLAS (wewnątrz NumPy) — BSD-3-Clause",
        "  https://github.com/OpenMathLib/OpenBLAS/blob/develop/LICENSE",
        "Biblioteki obrazów wewnątrz Pillow (libjpeg, libpng, freetype, HarfBuzz,",
        "  lcms2, libwebp, libtiff, OpenJPEG, Brotli, zlib i inne) — ich noty",
        "  autorskie są w tekście licencji Pillow wyżej.",
        "",
        "Kreator instalacji dla Windows zbudowany programem Inno Setup",
        "  (licencja w stylu BSD): https://jrsoftware.org/files/is/license.txt",
        "AppImage dla Linuksa używa uruchamiacza AppImage (MIT):",
        "  https://github.com/AppImage/type2-runtime/blob/main/LICENSE",
        "",
        "NIE są dołączane do paczki:",
        "  NCBI BLAST+ — program pobiera go na życzenie ze strony NCBI",
        "    (praca rządu USA, domena publiczna).",
        "  ViennaRNA — jej licencja zabrania rozpowszechniania jej za opłatą, a GPL",
        "    daje każdemu odbiorcy tego programu prawo przekazać go dalej za opłatą;",
        "    jedno z drugim nie może być w jednej paczce, więc ViennaRNA do niej nie",
        "    wchodzi. Przy instalacji z kodu źródłowego instaluje ją użytkownik:",
        "    https://www.tbi.univie.ac.at/RNA/",
        "",
    ]
    return "\n".join(lines) + "\n"


def main() -> int:
    text = collect()
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(text)
    print(f"zapisano {OUT} ({len(text)} znaków)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
