# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""Program paths — one place that knows where everything lives.

PKG_DIR   the package folder (gyracore_primer/)
ROOT      program files (main.py, assets/, docs/, LICENSE) — READ-ONLY when
          installed from a package
HOME      the folder where the program creates its own data: data/ and results/
ASSETS    graphics, icons, fonts
DOCS      documents (privacy policy, disclaimer, trademarks...)
SCRIPTS   launcher scripts
CONFIG_DIR  user settings (~/.config/gyracore_primer)

The program runs in two ways and the paths have to tell them apart:

* **from a repository copy** (git) — everything sits side by side, HOME == ROOT,
  so data/ and results/ are created in the program's own folder, as before;
* **installed from a package** (PyInstaller: .exe with a wizard, AppImage) — the
  program files live in a folder the user cannot write to (Program Files) or in
  a read-only image, so the data goes to the user's folder instead.
"""
import os
import sys

FROZEN = bool(getattr(sys, "frozen", False))

PKG_DIR = os.path.dirname(os.path.abspath(__file__))
#: files shipped with the program (in a package PyInstaller unpacks them itself)
ROOT = getattr(sys, "_MEIPASS", "") or os.path.dirname(PKG_DIR)
ASSETS = os.path.join(ROOT, "assets")
DOCS = os.path.join(ROOT, "docs")
SCRIPTS = os.path.join(ROOT, "scripts")
CONFIG_DIR = os.path.join(os.path.expanduser("~"), ".config", "gyracore_primer")

#: name of the data folder for an installed copy
APP_DIR_NAME = "GyraCore Primer Design"


def _user_home() -> str:
    """The folder for the program's data in the user's profile (Windows:
    %LOCALAPPDATA%, Linux/macOS: ~/.local/share or XDG_DATA_HOME)."""
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or os.path.join(
            os.path.expanduser("~"), "AppData", "Local")
        return os.path.join(base, APP_DIR_NAME)
    base = os.environ.get("XDG_DATA_HOME") or os.path.join(
        os.path.expanduser("~"), ".local", "share")
    return os.path.join(base, "gyracore-primer-design")


#: where the program CREATES its own folders (data/, results/)
HOME = _user_home() if FROZEN else os.path.dirname(PKG_DIR)


def asset(*parts: str) -> str:
    return os.path.join(ASSETS, *parts)


def doc(name: str) -> str:
    return os.path.join(DOCS, name)
