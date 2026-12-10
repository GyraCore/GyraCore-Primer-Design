# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""The documentation: a description of the whole program, without running the tools.

Everyone should be able to read what the program computes and with what, without
starting it — a reviewer, a colleague, someone simply curious. The description is
put together from the same sources as the program (the methodology steps, the
constants, the code through `inspect`, the citation list), so it cannot drift
apart from it — and these tests make sure nothing of the program drops out of it.
"""

import os

from gyracore_primer import audit, methods, report


def test_every_methodology_step_belongs_to_one_chapter():
    """A new methodology step not assigned to a chapter has to break this test.

    Otherwise a step added on the "About" page would quietly vanish from the
    description, and the reader would get an incomplete picture.
    """
    assigned = [t for _k, _pl, _en, _tool, steps_, _ipl, _ien in report.HANDBOOK
                  for t in steps_]
    assert len(assigned) == len(set(assigned)), "krok przypisany do dwóch rozdziałów"
    methodology_steps = [row[0] for row in methods.STEPS]
    missing = sorted(set(methodology_steps) - set(assigned))
    assert not missing, f"kroki metodyki bez rozdziału w opisie: {missing}"
    unknown_steps = sorted(set(assigned) - set(methodology_steps))
    assert not unknown_steps, f"rozdział wskazuje kroki, których nie ma: {unknown_steps}"


def test_every_tool_has_its_own_chapter():
    tools = {r[3] for r in report.HANDBOOK} - {None}
    missing = sorted(set(audit.TOOLS) - tools)
    assert not missing, f"narzędzia bez rozdziału: {missing}"


def test_the_description_needs_no_analysis():
    """It builds on a clean installation — without results, data or a network."""
    h = report.handbook_html()
    assert h.startswith("<!doctype html>") or h.lstrip().startswith("<!")
    assert len(h) > 100_000, "opis jest podejrzanie krótki"
    assert "Dokumentacja" in h and "Documentation" in h
    for frag in ("Jak to jest liczone", "Progi i kryteria", "Kod, który to policzył",
                 "Czego program nie robi", "Wszystkie źródła"):
        assert frag in h, f"brak sekcji: {frag}"


def test_the_description_has_a_chapter_for_every_tool():
    h = report.handbook_html()
    for _k, t_pl, t_en, _tool, _steps, _ipl, _ien in report.HANDBOOK:
        assert t_pl in h, f"brak rozdziału {t_pl}"
        assert t_en in h, f"brak rozdziału {t_en} (wersja angielska)"


def test_the_description_shows_the_code_with_file_and_lines():
    """A code excerpt without a file and a line number is useless to a reviewer."""
    h = report.handbook_html()
    assert "gyracore_primer/engine/design.py:" in h
    assert "gyracore_primer/assays/dpcr.py:" in h


def test_the_description_states_the_testing_status():
    """The release status has to be visible at once, not only in the caveats."""
    h = report.handbook_html()
    assert "Program jest w fazie testów" in h
    assert "The program is in testing" in h


def test_writing_the_description_creates_a_file(tmp_path):
    path = report.write_handbook(str(tmp_path / "docs"))
    assert os.path.basename(path) == report.HANDBOOK_FILE
    assert os.path.getsize(path) > 100_000


def test_the_chapter_intro_is_in_both_languages():
    """The English version must not contain a Polish paragraph.

    The intros are written separately in both languages precisely because a
    docstring exists in one language only — put in as it is, it would be a
    foreign body in the other version.
    """
    for _k, _pl, _en, _tool, _steps, i_pl, i_en in report.HANDBOOK:
        assert i_pl and i_en and i_pl != i_en
    h = report.handbook_html()
    # a fragment of the module docstring that used to go into the document
    assert "startery do klonowania ORF (otwartej ramki odczytu)" not in h


def _panel_en() -> str:
    """The English pane of the documentation alone (both languages are in one file)."""
    import re

    h = report.handbook_html()
    m = re.search(r'<div class="pane[^"]*" data-lang="en">', h)
    assert m, "nie ma panelu angielskiego"
    rest = h[m.end():]
    k = rest.find('<div class="pane')
    return rest[:k] if k > 0 else rest


def test_after_switching_to_english_there_is_not_one_polish_word():
    """The English version has to be English throughout — with no exceptions.

    We look at the text the reader sees, so we skip <script> and <style> (that is
    the page's code, not its content).

    The code excerpts are left out of the check, and only those: they are quoted
    source, not text written for the reader. The code is in English, but the
    messages the program produces stay Polish inside it, because they are the keys
    of the translation table and the values stored in the result files. Quoted
    source is not translated - the reader needs it as it stands. Everything the
    document says in its own voice, tables included, has to be English.
    """
    import re

    visible = re.sub(r"<pre class=\"code\">.*?</pre>", " ", _panel_en(), flags=re.S | re.I)
    visible = re.sub(r"<(script|style)\b.*?</\1>", " ", visible, flags=re.S | re.I)
    text_ = re.sub(r"<[^>]+>", " ", visible)
    polish = re.findall(r"[ąćęłńóśźżĄĆĘŁŃÓŚŹŻ]", text_)
    assert not polish, (
        f"w panelu angielskim jest {len(polish)} polskich znaków, np.: "
        + "; ".join(sorted({re.sub(r'\s+', ' ', text_[max(0, m.start() - 40):m.start() + 40])
                            for m in list(re.finditer(r'[ąćęłńóśźż]', text_))[:3]})))


def test_worded_values_are_translated():
    """The "strict" profile must not stay a Polish word in the English table.

    The code excerpts are left out, as in the test above: `"restrykcyjny"` is the
    value the program really passes around, and a quoted source that said
    anything else would be a lie.
    """
    import re

    pane = re.sub(r'<pre class="code">.*?</pre>', " ", _panel_en(), flags=re.S | re.I)
    assert "restrykcyjny" not in pane
    assert "strict" in pane
