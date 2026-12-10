# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""Translations: every Polish text the program shows has an English version.

Polish is the source language; an untranslated text stays Polish and in English
mode looks like a fault. These tests do not start the window — they take the
texts straight from the computation modules and from the source lists.
"""

import pytest

from gyracore_primer import i18n, methods
from gyracore_primer.assays import cloning, dpcr, methyl, sanger, snp
from gyracore_primer.engine import design as eng


@pytest.fixture(autouse=True)
def _en():
    """Every test works in English and on a clean list of gaps."""
    i18n.MISSING.clear()
    i18n.set_lang("en")
    yield
    i18n.set_lang("pl")
    i18n.MISSING.clear()


def _missing(texts):
    for t in texts:
        i18n.tr(t)
    return sorted(i18n.MISSING)


def test_the_gap_detection_mechanism_works():
    """If tr() stopped reporting the gaps, every test below would pass regardless
    of the state of the translations."""
    assert i18n.tr("Projektowanie") == "Design"
    assert _missing(["Jakiś zupełnie nowy napis po polsku"]) == \
        ["Jakiś zupełnie nowy napis po polsku"]


def test_every_source_has_an_english_version():
    assert _missing([r for _t, r in methods.REFERENCES]) == []


def test_the_engine_sources_have_an_english_version():
    assert _missing([r for _t, r in eng.REFERENCES]) == []


def test_the_methodology_descriptions_have_an_english_version():
    """methods.py holds PL/EN pairs — we check that none of them is empty."""
    rows = [r for r in methods.__dict__.values() if isinstance(r, list) and r
            and isinstance(r[0], tuple) and len(r[0]) == 2
            and all(isinstance(x, str) for x in r[0])]
    assert rows, "nie znalazłam żadnej listy opisów metodyki"
    for lst in rows:
        for pair in lst:
            pl, en = pair
            if pl.startswith("["):          # the source entry, not the description
                continue
            assert en.strip(), f"brak wersji angielskiej dla: {pl[:60]}"


def test_the_error_messages_have_an_english_version(lab, cpg_seq, plain_seq):
    """The user sees the errors — they have to be translated too."""
    texts = []
    for fn in (lambda: methyl.design("ACGT" * 5, lab),
               lambda: snp.design(plain_seq, 99999, ("A", "G"), lab),
               lambda: snp.parse_marked("ACGT" * 20 + "[X/Y]" + "ACGT" * 20),
               lambda: snp.parse_marked("ACGT" * 40),
               lambda: cloning.for_sequence("ATGACG", lab),
               lambda: sanger.plan("ACGT" * 5, lab),
               lambda: dpcr.concentration(0, 0, 0.85),
               lambda: dpcr.plan(0.0)):
        try:
            fn()
        except ValueError as e:
            texts.append(str(e))
    assert texts, "żaden z przypadków nie podniósł błędu"
    assert _missing(texts) == []


def test_the_dpcr_notes_have_an_english_version():
    texts = list(dpcr.concentration(1200, 20000, 0.85)["notes"])
    texts += dpcr.concentration(20000, 20000, 0.85)["notes"]
    texts += [dpcr.detection_limit()["note"]]
    assert _missing(texts) == []


def test_the_methylation_notes_have_an_english_version(cpg_seq, lab):
    out = methyl.design(cpg_seq, lab, kinds=["bsp", "msp"])
    texts = []
    for a in out["assays"].values():
        texts += list(a.get("notes") or [])
    texts += [str(v) for v in (out.get("errors") or {}).values()]
    assert texts, "brak uwag do sprawdzenia"
    assert _missing(texts) == []


def test_the_snp_notes_have_an_english_version(plain_seq, lab):
    out = snp.design(plain_seq, 600, ("A", "G"), lab)
    texts = []
    for a in out["assays"].values():
        texts += list(a.get("notes") or [])
    assert texts, "brak uwag do sprawdzenia"
    assert _missing(texts) == []


def test_the_environment_descriptions_have_an_english_version():
    from gyracore_primer.system import env
    texts = [
        "Windows — okno i obliczenia w tym systemie",
        "Linux (6.8.0) — brakuje: BLAST+",
        "Linux w WSL (Ubuntu)",
        "Windows: brakuje części obliczeniowej (primer3-py, BLAST+) — program może ją "
        "doinstalować sam (strona „Środowisko”), bez uprawnień administratora",
    ]
    assert env is not None
    assert _missing(texts) == []


def test_switching_the_language_works_both_ways():
    assert i18n.tr("Projektowanie") == "Design"
    i18n.set_lang("pl")
    assert i18n.tr("Projektowanie") == "Projektowanie"


# ── the language at the first start ─────────────────────────────────────────
def test_the_system_language_recognizes_polish(monkeypatch):
    """A Polish computer is to open the program in Polish, with no clicking."""
    for var in ("LC_ALL", "LC_MESSAGES", "LANGUAGE"):
        monkeypatch.setenv(var, "")
    monkeypatch.setenv("LANG", "pl_PL.UTF-8")
    assert i18n.system_lang() == "pl"


def test_a_system_language_other_than_polish_means_english(monkeypatch):
    for var in ("LC_ALL", "LC_MESSAGES", "LANGUAGE"):
        monkeypatch.setenv(var, "")
    for tag in ("en_US.UTF-8", "de_DE", "nl_NL", "cs_CZ.UTF-8"):
        monkeypatch.setenv("LANG", tag)
        assert i18n.system_lang() == "en", tag


def test_the_region_does_not_decide_the_language(monkeypatch):
    """“en_PL” is an English Windows in Poland — the program is to be in English."""
    for var in ("LC_ALL", "LC_MESSAGES", "LANGUAGE"):
        monkeypatch.setenv(var, "")
    monkeypatch.setenv("LANG", "en_PL.UTF-8")
    assert i18n.system_lang() == "en"


def test_a_list_of_languages_takes_the_first_one(monkeypatch):
    """The LANGUAGE variable is sometimes a list “pl:en” — the first entry counts."""
    for var in ("LC_ALL", "LC_MESSAGES", "LANG"):
        monkeypatch.setenv(var, "")
    monkeypatch.setenv("LANGUAGE", "pl:en")
    assert i18n.system_lang() == "pl"
