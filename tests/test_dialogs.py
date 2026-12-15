# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore
"""The dimming of the program window, and the Documentation button.

Two faults of the installed program met here. A dialog closed in a way nobody
handled left the semi-transparent cover over the whole window: it swallowed
every click and the program looked frozen. And the Documentation button rebuilt
the file on every click and asked, each time, whether to open it.

The checks that need a window are skipped where there is no screen; the ones
that read the source run everywhere, because that is what CI has.
"""

import io
import os
import re
import sys

import pytest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = io.open(os.path.join(HERE, "gyracore_primer", "gui", "app.py"),
                 encoding="utf-8").read()


def test_the_dimming_is_taken_and_given_back_in_one_place():
    """Only `dim_for` may count the dimming.

    Every dialog used to give it back in its own closing method, and a window
    closed any other way left the counter raised for good.
    """
    body = re.sub(r"def dim_(acquire|release)\(\):", "", SOURCE)
    calls = [m for m in re.findall(r"\bdim_(?:acquire|release)\(\)", body)]
    assert len(calls) == 2, f"dim_acquire/dim_release outside dim_for: {len(calls)} calls"
    for who in ("class AppDialog", "class DialogBase", "class ProgressDialog"):
        start = SOURCE.index(who)
        end = SOURCE.index("\nclass ", start + 1)
        assert "dim_for(self)" in SOURCE[start:end], f"{who} does not use dim_for"


def test_the_documentation_button_does_not_ask():
    """A click on Documentation opens the documentation — it does not put a
    question in front of the user."""
    start = SOURCE.index("def _how_it_works")
    end = SOURCE.index("def _handbook_note")
    body = SOURCE[start:end]
    assert "askyesno" not in body
    assert "_handbook" in body and "env.open_path" in body


def test_the_build_puts_the_documentation_into_the_package():
    """It is the same for every copy of this version, so it is built once, at
    packaging time, and not on each user's computer."""
    spec = io.open(os.path.join(HERE, "packaging", "gyracore_primer.spec"),
                   encoding="utf-8").read()
    assert "report.write_handbook" in spec
    from gyracore_primer.system import selftest
    assert "documentation" in [name for name, _fn in selftest.CHECKS]


def _no_screen():
    """The reason the checks with a real window cannot run here, or an empty string."""
    try:
        import tkinter                                          # noqa: F401
    except ImportError:
        return "brak tkinter"
    try:
        import customtkinter                                    # noqa: F401
    except ImportError:
        return "brak customtkinter"
    if sys.platform.startswith("linux") and not os.environ.get("DISPLAY"):
        return "brak ekranu (DISPLAY)"
    return ""


#: the checks above read the source and run everywhere, these need a window
needs_screen = pytest.mark.skipif(bool(_no_screen()), reason=_no_screen() or "ok")


@pytest.fixture(scope="module")
def app():
    import tkinter
    from gyracore_primer.gui import app as mod
    mod.record_consent(mod.load_settings())
    w = mod.GyraCorePrimerApp()
    _pump(w, 3.0)
    yield mod, w
    try:
        w.destroy()
    except tkinter.TclError:
        pass


def _pump(w, seconds):
    import time
    end = time.time() + seconds
    while time.time() < end:
        w.update()
        time.sleep(0.01)


def _dims(mod, w):
    return [c for c in w.winfo_children()
            if isinstance(c, mod.DimCover) and c.winfo_exists()]


@needs_screen
def test_a_dialog_destroyed_by_itself_gives_the_dimming_back(app):
    mod, w = app
    d = mod.AppDialog(w, "Test", "test", "info", (("OK", True, True),))
    _pump(w, 0.6)
    assert len(_dims(mod, w)) == 1
    d.destroy()                      # no _done(): the way the dimming used to leak
    _pump(w, 1.0)
    assert _dims(mod, w) == []
    assert mod._Dim.count == 0


@needs_screen
def test_the_dimming_stays_while_a_dialog_is_open(app):
    mod, w = app
    d = mod.AppDialog(w, "Test", "test", "question",
                      (("Tak", True, True), ("Nie", False, False)))
    _pump(w, 3.5)                    # longer than the watchdog of DimCover
    assert len(_dims(mod, w)) == 1
    d._done(True)
    _pump(w, 1.0)
    assert _dims(mod, w) == []


@needs_screen
def test_a_dimming_with_nothing_to_dim_goes_away(app):
    mod, w = app
    mod.dim_acquire()                # as if a dialog had failed while being built
    _pump(w, 0.5)
    assert len(_dims(mod, w)) == 1
    _pump(w, 3.0)
    assert _dims(mod, w) == []
    assert mod._Dim.count == 0


def _clicks(mod, w, monkeypatch, times=3):
    """Clicks "Documentation" `times` times. Returns (builds, opens)."""
    from gyracore_primer import report
    built, opened = [], []
    original = report.write_handbook

    def counted(folder):
        built.append(folder)
        return original(folder)

    monkeypatch.setattr(report, "write_handbook", counted)
    monkeypatch.setattr(mod.report, "write_handbook", counted)
    monkeypatch.setattr(mod.env, "open_path", lambda p: opened.append(p))
    w.show("about")
    _pump(w, 1.5)
    for _ in range(times):
        w._how_it_works()
        _pump(w, 2.0)
    return built, opened


@needs_screen
def test_the_documentation_that_came_with_the_program_is_only_opened(app, monkeypatch,
                                                                    tmp_path):
    """The build puts it in the package, so no computer builds it again."""
    mod, w = app
    from gyracore_primer import report
    made = os.path.join(_docs_dir(), report.HANDBOOK_FILE)
    os.makedirs(os.path.dirname(made), exist_ok=True)
    report.write_handbook(os.path.dirname(made))          # as the build leaves it
    built, opened = _clicks(mod, w, monkeypatch)
    assert built == [], "it built the documentation although the package has it"
    assert len(opened) == 3
    assert _dims(mod, w) == [] and getattr(w, "_pcover", None) is None


@needs_screen
def test_without_that_file_it_is_built_once_and_then_opened(app, monkeypatch):
    """A copy from git has no built file — then one click builds it, the rest
    only open it."""
    mod, w = app
    from gyracore_primer import report
    for folder in (_docs_dir(), os.path.join(mod.HOME, "docs")):
        try:
            os.remove(os.path.join(folder, report.HANDBOOK_FILE))
        except OSError:
            pass
    w._handbook = ""
    built, opened = _clicks(mod, w, monkeypatch)
    assert len(built) == 1, f"built {len(built)} times instead of once"
    assert len(opened) == 3, f"opened {len(opened)} times instead of three"
    assert os.path.isfile(opened[0])


def _docs_dir():
    from gyracore_primer import paths
    return paths.DOCS
