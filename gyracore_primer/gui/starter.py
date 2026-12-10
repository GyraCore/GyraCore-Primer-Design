#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""
GyraCore Primer Design — the entry point.

  python3 main.py            # the full program (Linux; on Windows: py main.py)

First it checks that the interface works (tkinter, customtkinter, Pillow).
If something is missing it offers to install it and starts again.
The rest of the tools are checked by the window itself (the "Environment" page).
"""

import os
import sys

# An exception to the "paths come from paths.py" rule: before the program
# folder is on sys.path, gyracore_primer.paths cannot be imported. Everywhere
# else in the program the paths come from paths.py only.
HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if HERE not in sys.path:
    sys.path.insert(0, HERE)


def _tk_missing_message():
    msg = ("GyraCore Primer Design: brak modułu tkinter.\n"
           "Ubuntu/Debian:  sudo apt install python3-tk\n"
           "Windows:     zainstaluj Python z python.org (z opcją tcl/tk).")
    print(msg, file=sys.stderr)
    return 1


def _ensure_ui() -> bool:
    missing = []
    for mod, pkg in (("customtkinter", "customtkinter"), ("PIL.ImageTk", "Pillow")):
        try:
            __import__(mod)
        except Exception:                                    # noqa: BLE001
            missing.append(pkg)
    if not missing:
        return True
    import tkinter as tk
    from tkinter import messagebox
    root = tk.Tk()
    root.withdraw()
    ok = messagebox.askyesno(
        "GyraCore Primer Design",
        "Do uruchomienia interfejsu brakuje pakietów:\n  " + ", ".join(missing)
        + "\n\nZainstalować je teraz (pip)?")
    root.destroy()
    if not ok:
        return False
    from gyracore_primer.system import env
    if not env.pip_install(missing, print):
        import tkinter as tk2
        from tkinter import messagebox as mb
        r = tk2.Tk()
        r.withdraw()
        mb.showerror("GyraCore Primer Design",
                     "Instalacja nie powiodła się. W terminalu uruchom:\n"
                     f"{sys.executable} -m pip install " + " ".join(missing))
        r.destroy()
        return False
    # ponowne uruchomienie z tymi samymi argumentami
    os.execv(sys.executable, [sys.executable] + sys.argv)
    return True


def main():
    try:
        import tkinter  # noqa: F401
    except ImportError:
        return _tk_missing_message()
    if not _ensure_ui():
        return 1
    from gyracore_primer.gui import app
    # run() returns 1 when the user did not accept the terms
    return app.run() or 0


if __name__ == "__main__":
    sys.exit(main())
