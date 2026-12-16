# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""Does the built package really carry everything the program computes with?

PyInstaller packs what it can see, and twice it could not see something that
only compiled code imports - both times the broken package reached the user:

* 4.7.x - the thermodynamic parameters of libprimer3 (data files) were left
  out, and importing primer3 killed the process;
* 4.8.0, 4.8.1 - `primer3.p3helpers` was left out, because `thermoanalysis`
  imports it from inside Cython-generated code, and `primer3.bindings` could
  not be imported at all.

The tests of the source tree cannot catch either of those: there the packages
are complete. This check runs INSIDE the built program, and the release build
runs it on what it has just built:

    GyraCorePrimerDesign --self-test

It opens no window and needs no screen, so it works on a build runner. It
writes one line per check and returns 0 when everything is in place.
"""
import sys
import traceback
from typing import Callable, List, Tuple


def _primer3() -> str:
    """primer3-py: both compiled extensions and the parameters of libprimer3."""
    import primer3
    if not hasattr(primer3, "bindings"):
        raise RuntimeError("primer3.bindings is not there (a missing submodule?)")
    if not hasattr(primer3.bindings, "design_primers"):
        raise RuntimeError("primer3.bindings.design_primers is not there")
    tm = primer3.bindings.calc_tm("ACGTACGTACGTACGTACGT")
    if not (40.0 < tm < 80.0):
        raise RuntimeError(f"calc_tm returned {tm}, which is not a melting point")
    return f"{primer3.__version__}, calc_tm = {tm:.2f} °C"


def _biopython() -> str:
    import Bio
    import Bio.SeqIO                                            # noqa: F401
    return Bio.__version__


def _numpy() -> str:
    import numpy
    return numpy.__version__


def _openpyxl() -> str:
    import openpyxl
    return openpyxl.__version__


def _pillow() -> str:
    import PIL
    import PIL._tkinter_finder                                  # noqa: F401
    return PIL.__version__


def _tkinter() -> str:
    """Only the import - a window needs a screen, a build runner has none."""
    import tkinter
    return str(tkinter.TkVersion)


def _own_files() -> str:
    """The icons and the legal documents the program opens from its own folder."""
    import os
    from gyracore_primer import paths
    out = []
    for name, folder in (("assets", paths.ASSETS), ("docs", paths.DOCS)):
        if not os.path.isdir(folder):
            raise RuntimeError(f"{name} is not in the package ({folder})")
        n = len(os.listdir(folder))
        if n == 0:
            raise RuntimeError(f"{name} is in the package but empty ({folder})")
        out.append(f"{name}: {n}")
    return ", ".join(out)


def _code_excerpts() -> str:
    """The code the Documentation and the reviewer pack quote.

    inspect.getsourcelines() needs the .py files, and a package holds only
    compiled modules unless they are added as data. Without them both documents
    came out with no code at all, in both languages, while from the source tree
    they were complete - nothing in the source tree could notice.
    """
    from gyracore_primer import audit
    rows = audit.excerpts("oligo", None)
    if not rows:
        raise RuntimeError("no code excerpts - the .py files are not in the package")
    return f"{len(rows)} fragments, e.g. {rows[0]['name']}"


def _handbook() -> str:
    """The documentation built into the package.

    It is the same for everyone who has this version, so the build writes it
    once (packaging/gyracore_primer.spec) and it travels ready - the button only
    opens it. If the build step were to fall out, the program would quietly go
    back to building half a megabyte on every computer, so the package is asked
    whether it has it, and whether it is this version's.
    """
    import os
    from gyracore_primer import paths, report
    from gyracore_primer.version import VERSION
    path = os.path.join(paths.DOCS, report.HANDBOOK_FILE)
    if not paths.FROZEN and not os.path.isfile(path):
        return "a copy from git: it is built when the button is clicked"
    if not os.path.isfile(path):
        raise RuntimeError(f"the documentation is not in the package ({path})")
    with open(path, encoding="utf-8") as fh:
        head = fh.read(4096)
    if f"{report.APP_NAME} {VERSION}" in head:
        return f"{os.path.getsize(path) / 1e6:.1f} MB, version {VERSION}"
    raise RuntimeError(f"the documentation in the package is from another version ({path})")


def _optional_packages() -> str:
    """The optional packages the user may add to an installed copy.

    It never fails: they are optional. It is here because this is the only place
    that looks INSIDE the built program - without it there is no way to tell
    whether what the user downloaded through the "Environment" page is actually
    visible to the program that is supposed to use it.
    """
    from gyracore_primer.system import pypkg
    pypkg.enable()
    try:
        import RNA
        return f"ViennaRNA {getattr(RNA, '__version__', '?')} (from {pypkg.TARGET})"
    except ImportError:
        return "ViennaRNA: not installed (optional)"


CHECKS: List[Tuple[str, Callable[[], str]]] = [
    ("primer3-py", _primer3),
    ("biopython", _biopython),
    ("numpy", _numpy),
    ("openpyxl", _openpyxl),
    ("pillow", _pillow),
    ("tkinter", _tkinter),
    ("own files", _own_files),
    ("code excerpts", _code_excerpts),
    ("documentation", _handbook),
    ("optional packages", _optional_packages),
]


def run(out=None) -> int:
    """Runs every check. Returns 0 when all of them pass, 1 otherwise."""
    out = out or sys.stdout
    bad = 0
    for name, fn in CHECKS:
        try:
            print(f"OK    {name}: {fn()}", file=out)
        except Exception as e:                                   # noqa: BLE001
            bad += 1
            print(f"FAIL  {name}: {type(e).__name__}: {e}", file=out)
            traceback.print_exc(file=out)
    print(f"--- {len(CHECKS) - bad}/{len(CHECKS)} OK", file=out)
    return 1 if bad else 0
