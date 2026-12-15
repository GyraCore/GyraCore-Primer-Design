# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore
"""“What is on the disk”: a gap you can fill, and one you cannot.

The page reported what was missing and left the user to find the right button
somewhere above. Worse, it reported a missing BLAST database the same way
whether it could be built or not — and without working BLAST+ it cannot be
built at all, which is why "Environment" said everything was fine while "Data
and databases" said nothing could be computed.

Each entry that is missing now carries the button that fetches it, and one that
cannot be fetched for want of a tool is red and leads to "Environment".
"""

import io
import os
import sys

import pytest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = io.open(os.path.join(HERE, "gyracore_primer", "gui", "app.py"),
                 encoding="utf-8").read()


def test_every_reported_gap_has_a_button():
    """Every key the data status can report is in DS_FIX."""
    from gyracore_primer.data import datasets
    keys = set()
    src = io.open(datasets.__file__, encoding="utf-8").read()
    import re
    for m in re.finditer(r'\{"key": "([a-z_]+)"', src):
        keys.add(m.group(1))
    for m in re.finditer(r'\("([a-z_]+)", "Baza BLAST', src):
        keys.add(m.group(1))
    start = SOURCE.index("DS_FIX = {")
    end = SOURCE.index("DS_BTN_W")
    listed = set(re.findall(r'"([a-z_]+)":', SOURCE[start:end]))
    assert keys and keys <= listed, f"no button for: {sorted(keys - listed)}"


def _no_screen():
    try:
        import tkinter                                          # noqa: F401
        import customtkinter                                    # noqa: F401
    except ImportError as e:
        return str(e)
    if sys.platform.startswith("linux") and not os.environ.get("DISPLAY"):
        return "brak ekranu (DISPLAY)"
    return ""


needs_screen = pytest.mark.skipif(bool(_no_screen()), reason=_no_screen() or "ok")


@pytest.fixture(scope="module")
def app():
    import tkinter
    from gyracore_primer.gui import app as mod
    mod.record_consent(mod.load_settings())
    w = mod.GyraCorePrimerApp()
    import time
    end = time.time() + 3.0
    while time.time() < end:
        w.update()
        time.sleep(0.01)
    yield mod, w
    try:
        w.destroy()
    except tkinter.TclError:
        pass


MISSING_DB = {"key": "rna_db", "label": "Baza BLAST RNA", "ok": False, "required": True,
              "path": "", "size_mb": 0, "detail": "brak"}
MISSING_INDEX = {"key": "index", "label": "Indeks sekwencji RefSeq", "ok": False,
                 "required": True, "path": "", "size_mb": 0,
                 "detail": "brak — pobierz dane organizmu"}


@needs_screen
def test_a_missing_database_offers_to_build_it(app, monkeypatch):
    mod, w = app
    from gyracore_primer.system import blast
    monkeypatch.setattr(blast, "works", lambda cfg=None: (True, ""))
    label, action, blocked = w._ds_action(MISSING_DB)
    assert action is not None and not blocked
    assert "bazę RNA" in label


@needs_screen
def test_without_blast_the_database_row_is_blocked_and_red(app, monkeypatch):
    mod, w = app
    from gyracore_primer.system import blast
    monkeypatch.setattr(blast, "works", lambda cfg=None: (False, "pliki są, ale nie działa"))
    label, action, blocked = w._ds_action(MISSING_DB)
    assert blocked == "pliki są, ale nie działa"
    assert action is not None                      # it leads to Environment
    res = {"items": [MISSING_DB], "files": [], "free_gb": 10.0}
    w._render_ds(res, [MISSING_DB], [], [])
    reds = _colours(mod, w.ds_box, mod.BAD)
    assert reds, "a gap that cannot be filled is not marked red"


@needs_screen
def test_a_missing_index_offers_the_download(app):
    mod, w = app
    label, action, blocked = w._ds_action(MISSING_INDEX)
    assert action is not None and not blocked
    assert label


def _colours(mod, parent, colour):
    """Every label of this colour under `parent`."""
    found = []

    def walk(wdg):
        for c in wdg.winfo_children():
            try:
                if isinstance(c, mod.ctk.CTkLabel) and c.cget("text_color") == colour:
                    found.append(c.cget("text"))
            except Exception:                                   # noqa: BLE001
                pass
            walk(c)
    walk(parent)
    return found
