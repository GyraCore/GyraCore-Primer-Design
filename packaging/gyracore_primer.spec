# -*- mode: python ; coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""The recipe for PyInstaller: out of the program code it makes one folder with
an executable that runs without Python or any packages being installed.

It builds ONLY on the system the result is meant for - Windows builds the file
for Windows, Linux for Linux (PyInstaller cannot build "across").
Out of that folder comes the installer wizard (Windows: packaging/installer.iss)
or a single AppImage file (Linux: packaging/build_linux.sh).

    pyinstaller packaging/gyracore_primer.spec --noconfirm

The data bundled with the program: assets/ (the icons), docs/ (the legal
documents, shown in the window), LICENSE, NOTICE, CHANGELOG.md, README.md and
README.pl.md, CITATION.cff - the program opens and reads them, so they have to be
in the package.
"""
import os
import re
import sys

from PyInstaller.utils.hooks import (collect_data_files, collect_dynamic_libs,
                                     collect_submodules)

ROOT = os.path.abspath(os.path.join(os.getcwd()))
IS_WIN = sys.platform.startswith("win")
NAME = "GyraCorePrimerDesign"
PUBLISHER = "GyraCore"

_ver = open(os.path.join(ROOT, "gyracore_primer", "version.py"), encoding="utf-8").read()
VERSION = re.search(r'VERSION = "([^"]+)"', _ver).group(1)
VER4 = tuple(int(x) for x in (VERSION.split(".") + ["0", "0", "0"])[:3]) + (0,)


def _version_resource():
    """The properties of the .exe file on Windows: the publisher is GyraCore, not
    an "unknown publisher". (The SmartScreen warning comes from the lack of a
    certificate signature and not from these fields - but without them the
    "Properties" window would be empty.)"""
    txt = f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={VER4}, prodvers={VER4}, mask=0x3f, flags=0x0,
                    OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('040904B0', [
        StringStruct('CompanyName', '{PUBLISHER}'),
        StringStruct('FileDescription', 'GyraCore Primer Design'),
        StringStruct('FileVersion', '{VERSION}'),
        StringStruct('InternalName', '{NAME}'),
        StringStruct('LegalCopyright',
                     'Copyright (C) 2026 {PUBLISHER}. GNU GPL v3.0 or later.'),
        StringStruct('OriginalFilename', '{NAME}.exe'),
        StringStruct('ProductName', 'GyraCore Primer Design'),
        StringStruct('ProductVersion', '{VERSION}')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"""
    out = os.path.join(ROOT, "build", "version_info.txt")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(txt)
    return out

# The documentation ("What the program computes, how and on what basis") is the
# same for everyone who has this version - it is put together out of the
# program's own code - so it is built HERE, once, and travels in the package
# ready. The button in the window then only opens it instead of rebuilding the
# same half a megabyte on every click, on every computer. It lands in docs/,
# next to the other documents the program shows, and goes into the package with
# the whole folder (below).
sys.path.insert(0, ROOT)
from gyracore_primer import report                                     # noqa: E402
_handbook = report.write_handbook(os.path.join(ROOT, "docs"))
print(f"[spec] documentation built: {_handbook} "
      f"({os.path.getsize(_handbook) / 1e6:.1f} MB)")

datas = [
    (os.path.join(ROOT, "assets"), "assets"),
    (os.path.join(ROOT, "docs"), "docs"),
]
for f in ("LICENSE", "NOTICE", "CHANGELOG.md", "README.md", "README.pl.md",
          "CITATION.cff"):
    p = os.path.join(ROOT, f)
    if os.path.exists(p):
        datas.append((p, "."))
# the themes and fonts of customtkinter (the library reads them from its own folder)
datas += collect_data_files("customtkinter")
# primer3-py carries the thermodynamic parameters of libprimer3 as data files
# (primer3/src/libprimer3/primer3_config). They are not optional: without them
# the C library longjmps out of its error handler while primer3 is being
# imported and the process dies with a segmentation fault - the program then
# reports primer3-py as missing, in a package that has it.
datas += collect_data_files("primer3")
# primer3-py is two compiled extensions, not one: thermoanalysis imports
# p3helpers while it initialises, from inside Cython-generated code that no
# static analysis can see. Without collect_submodules PyInstaller packs
# thermoanalysis alone, the import of primer3.bindings then dies with
# "No module named 'primer3.p3helpers'", and the program reports primer3-py as
# too old - in a package that has the newest one.
# The program's own .py files, as data. PyInstaller puts only compiled modules
# in the package, and inspect.getsourcelines() needs the source: without it
# audit.excerpts() returns nothing, so the Documentation and the reviewer pack
# came out with no code at all - in both languages - while from the source tree
# they were complete. Shipping the sources also suits a GPL program.
datas += collect_data_files("gyracore_primer", include_py_files=True)

primer3_hidden = collect_submodules("primer3")
primer3_binaries = collect_dynamic_libs("primer3")

hidden = [
    "customtkinter", "PIL._tkinter_finder", "primer3", "Bio", "Bio.SeqIO",
    "numpy", "openpyxl",
] + primer3_hidden

a = Analysis(
    [os.path.join(ROOT, "main.py")],
    pathex=[ROOT],
    binaries=primer3_binaries,
    datas=datas,
    hiddenimports=hidden,
    hookspath=[],
    runtime_hooks=[],
    # heavy libraries the program does not use - without them the package is smaller
    # "RNA" is ViennaRNA. Its licence forbids redistributing it for a fee, while
    # the GPL grants every recipient of this program the right to pass it on for a
    # fee - so the two cannot travel in one package, whatever this program costs
    # (nothing). Hence it stays out of the build; without it the program works and
    # skips the template accessibility test. From the source code the user installs
    # it themselves, and nothing is redistributed then.
    excludes=["RNA", "matplotlib", "scipy", "pandas", "pytest", "IPython", "tornado",
              "notebook", "setuptools._distutils"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name=NAME,
    debug=False,
    strip=False,
    upx=False,
    console=False,                       # okno programu, bez czarnej konsoli
    icon=os.path.join(ROOT, "assets", "primer_design_icon.ico") if IS_WIN else None,
    version=_version_resource() if IS_WIN else None,
)
coll = COLLECT(
    exe, a.binaries, a.datas,
    strip=False, upx=False, name=NAME,
)
