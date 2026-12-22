# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""Pressing "Przerwij" is not an error.

Stopping a download showed an error window: "CancelledError: przerwano
pobieranie". The user had just decided to stop it — calling that a fault is
wrong, and it says nothing about what happens to the megabytes already
fetched. They stay: the part is kept in a .part file and the next attempt
continues it with a Range request (data/datasets.py download()).
"""

import io
import os
import sys

import pytest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = io.open(os.path.join(HERE, "gyracore_primer", "gui", "app.py"),
                 encoding="utf-8").read()


def test_a_cancellation_never_reaches_the_error_path():
    """Every worker thread tells them apart before the queue."""
    assert SOURCE.count("except datasets.CancelledError:") == \
        SOURCE.count('self.q.put(("data_error"'), \
        "a path that reports a cancellation as an error is left"
    assert 'self.q.put(("data_cancelled"' in SOURCE


def test_the_cancellation_message_says_the_download_resumes():
    start = SOURCE.index("def _on_data_cancelled")
    body = SOURCE[start:SOURCE.index("def _on_data_error")]
    assert "showerror" not in body, "it still puts an error window up"
    assert "Pobieranie przerwane" in body
    assert "zostaje" in body, "it does not say what happens to what was downloaded"


def test_the_download_really_resumes():
    """So the message is not a promise the program does not keep."""
    src = io.open(os.path.join(HERE, "gyracore_primer", "data", "datasets.py"),
                  encoding="utf-8").read()
    assert 'headers["Range"] = f"bytes={have}-"' in src
    assert 'part = dest + ".part"' in src


def _no_screen():
    try:
        import tkinter                                          # noqa: F401
        import customtkinter                                    # noqa: F401
    except ImportError as e:
        return str(e)
    if sys.platform.startswith("linux") and not os.environ.get("DISPLAY"):
        return "brak ekranu (DISPLAY)"
    return ""


@pytest.mark.skipif(bool(_no_screen()), reason=_no_screen() or "ok")
def test_on_a_running_window_it_shows_no_error(monkeypatch):
    import time
    import tkinter
    from gyracore_primer.gui import app as mod
    mod.record_consent(mod.load_settings())
    w = mod.GyraCorePrimerApp()
    try:
        end = time.time() + 3.0
        while time.time() < end:
            w.update()
            time.sleep(0.01)
        shown = []
        monkeypatch.setattr(mod.messagebox, "showerror",
                            lambda *a, **k: shown.append(("error", a)))
        monkeypatch.setattr(mod.messagebox, "showwarning",
                            lambda *a, **k: shown.append(("warning", a)))
        said = []
        monkeypatch.setattr(w, "_data_msg", lambda text, **k: said.append(text))
        monkeypatch.setattr(w, "refresh_data_status", lambda *a, **k: None)
        w.busy = "przygotowanie danych"
        w._on_data_cancelled()
        end = time.time() + 0.5
        while time.time() < end:
            w.update()
            time.sleep(0.01)
        assert not shown, f"it put a window up: {shown}"
        # the window runs in whichever language it is set to
        assert said and any(word in said[0].lower()
                            for word in ("przerwane", "stopped")), said
        assert w.busy is None, "the program stayed marked busy after the cancel"
    finally:
        try:
            w.destroy()
        except tkinter.TclError:
            pass
