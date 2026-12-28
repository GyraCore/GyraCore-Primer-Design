# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""Switching the language must not hide the work.

Projects are not Polish or English: they are folders on a disk, read the same
way whatever the window says (data/projects.py), and the reports inside them
are written with both languages in one file and a switch between them
(report.py). Someone working in English must be able to open a project a
colleague made in Polish.

What did go wrong: after the window was rebuilt for the new language, the list
of projects was read again only if results happened to be loaded. With none
open, the project chooser kept whatever it held before.
"""

import io
import json
import os
import sys
import time

import pytest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = io.open(os.path.join(HERE, "gyracore_primer", "gui", "app.py"),
                 encoding="utf-8").read()


def test_the_projects_folder_does_not_depend_on_the_language():
    from gyracore_primer.data import migrate
    assert migrate.RESULTS_DIR == "results", \
        "the folder a project lands in must be the same in both languages"


def test_a_report_carries_both_languages():
    """So a project computed in Polish opens in English too."""
    src = io.open(os.path.join(HERE, "gyracore_primer", "report.py"),
                  encoding="utf-8").read()
    assert 'for lang in ("pl", "en"):' in src
    assert 'data-lang=' in src, "there is no way to switch inside the document"


def test_the_rebuild_reads_the_projects_again():
    start = SOURCE.index("def _rebuild_ui_inner")
    body = SOURCE[start:SOURCE.index("def _splash_step")]
    before = body.index("self.refresh_projects()")
    gate = body.index("if res_dir and os.path.isdir(res_dir):")
    assert before < gate, \
        "the projects are read again only when results are loaded"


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
def test_a_project_survives_the_language_switch(tmp_path):
    import tkinter
    from gyracore_primer.gui import app as mod

    base = tmp_path / "results"
    (base / "Projekt_po_polsku" / "main-variant").mkdir(parents=True)
    with open(base / "Projekt_po_polsku" / "project.json", "w") as fh:
        json.dump({"name": "Projekt po polsku"}, fh)

    cfg = mod.load_settings()
    cfg["outdir"] = str(base)
    mod.save_settings(cfg)
    mod.record_consent(cfg)
    w = mod.GyraCorePrimerApp()
    try:
        _pump(w, 3.5)
        w.refresh_projects()
        before = [p["name"] for p in w.projects]
        assert before == ["Projekt po polsku"], before

        w.projects = []                       # as a rebuild could leave it
        w._rebuild_ui_inner()                 # what switching the language does
        _pump(w, 2.0)

        after = [p["name"] for p in w.projects]
        assert after == before, f"the project disappeared with the language: {after}"
        rows = w.project_list.winfo_children()
        assert len(rows) == 1, f"the card shows {len(rows)} projects instead of one"
    finally:
        try:
            w.destroy()
        except tkinter.TclError:
            pass


def _pump(w, seconds):
    end = time.time() + seconds
    while time.time() < end:
        w.update()
        time.sleep(0.01)


def test_no_redraw_is_skipped_because_of_a_signature_that_outlived_its_widget():
    """The trap this release is about, kept shut in both places that cache one.

    A signature kept on the window outlives the widget it describes. After a
    rebuild the widget is new and empty, the signature still matches, the redraw
    is skipped as unnecessary, and the user sees an empty card. The project list
    keeps its signature on the card itself; the data list checks whether its box
    has anything in it.
    """
    start = SOURCE.index("def _project_list_render")
    body = SOURCE[start:SOURCE.index("def ", start + 40)]
    assert "box._hf_list_sig" in body, "the signature is back on the window"
    assert "self._project_list_sig" not in SOURCE

    assert ('if sig != getattr(self, "_ds_sig", None) or not self.ds_box.winfo_children()'
            in SOURCE), "nothing forces the data list to be drawn into a new, empty box"
