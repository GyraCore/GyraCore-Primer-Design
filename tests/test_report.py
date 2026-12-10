# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""The HTML report: the project tree, both language versions and the printout.

These tests render the whole report from realistic data. The reason is concrete:
removing the PDF generator took a function the HTML report used with it, and no
test noticed — because none of them built a report to the end.
"""
import os

import pytest

from gyracore_primer import i18n, report
from gyracore_primer.assays import results as R


@pytest.fixture
def gen():
    """A gene with one pair — just enough to go through all the views."""
    return {
        "symbol": "TESTG", "gene_id": "900001", "mode": "main",
        "mode_label": "wariant główny", "status": "ok", "organism": "Homo sapiens",
        "profile": "restrykcyjny", "source": "local", "generated": "2026-11-27 10:00",
        "main_accession": "NM_900001.1", "main_label": "MANE Select", "main_length": 1200,
        "main_description": "gen testowy", "n_transcripts": 2, "n_coding": 2,
        "n_targets": 2, "n_junctions": 3, "n_common_junctions": 1,
        "n_unique_junctions": 1, "n_recommended": 1, "n_specific": 1, "common_nt": 900,
        "lab": {"lab_mg": 3.0, "lab_primer_nm": 500.0, "lab_dntp": 0.8, "lab_mv": 50.0},
        "pairs": [{
            "rank": 1, "left_seq": "AGTTCCATCACCCTAAGTAACCG",
            "right_seq": "GGAATGAGCGCGTCGTAGTC", "left_start": 103, "left_len": 23,
            "right_start": 165, "right_len": 20, "left_tm": 59.8, "right_tm": 61.2,
            "left_gc": 47.8, "right_gc": 60.0, "product_size": 63, "penalty": 4.398,
            "design_step": "starter na wspólnym złączu", "mode": "main",
            "junction_kind": "EEJ", "eej_primer": "R", "junction_pos": 150,
            "junction_1based": 151, "junction_5p_nt": 16, "junction_3p_nt": 4,
            "junction_unique": False, "junction_context": "ACGT|ACGT",
            "left_hairpin_tm": 0.0, "right_hairpin_tm": 0.0, "left_homodimer_tm": -42.9,
            "right_homodimer_tm": 16.5, "heterodimer_tm": -18.7, "homodimer3_left": 2,
            "homodimer3_right": 2, "heterodimer3": 2, "structure_note": "OK",
            "end_dimer_tm": 7.1, "end_dimer_detail": "R/R", "left_tm_lab": 64.4,
            "right_tm_lab": 66.0, "product_tm": 78.5, "left_exons": "ex1",
            "right_exons": "ex1/ex2", "site_pair_prob_f": 0.21, "site_pair_prob_r": 0.19,
            "recommended": True, "spec_ok": True, "spec_text": "specyficzna",
            "offtarget_status": "ok", "offtargets": [], "gdna_status": "ok",
            "gdna_text": "chroniona złączem", "gdna_hits": [], "main_specific": True,
            "pan_isoform": False, "covered_variants": ["NM_900001.1"],
            "missed_variants": [], "variant_products": {"NM_900001.1": ["63 bp F/R"]},
        }],
    }


@pytest.fixture
def analyses():
    oligo = R.envelope("oligo", {"seqs": ["AGTTCCATCACCCTAAGTAACCG"], "kinds": ["primer"]},
                       {"profile": "restrykcyjny", "lab": {"lab_mg": 3.0}},
                       {"oligos": [{"seq": "AGTTCCATCACCCTAAGTAACCG", "len": 23,
                                    "tm_lab": 64.4, "gc": 47.8, "hairpin_tm": 0.0}],
                        "profile": "restrykcyjny"}, label="TESTG-F")
    dp = R.envelope("dpcr", {"kind": "conc", "positives": "4800"},
                    {"partitions": "20000", "partition_nl": "0.85"},
                    {"lambda": 0.2744, "copies_per_ul": 322.87, "cv": 1.45,
                     "notes": ["podaj liczbę partycji [12]"]}, label="concentration")
    return {"oligo": [oligo], "dpcr": [dp]}


# ── drzewo projektu ─────────────────────────────────────────────────────────
def test_the_report_has_a_tree_with_the_design_and_the_tools(gen, analyses):
    """The layout that was wanted: primer design with its variants, and under it
    every tool with its own analyses."""
    html = report.interactive_html({"main": [gen], "pan": [gen]}, "Projekt",
                                   analyses=analyses)
    assert "Projektowanie starterów" in html and "Primer design" in html
    assert 'data-view="d/main/g/TESTG"' in html
    assert 'data-view="d/pan/g/TESTG"' in html
    assert 'data-view="t/oligo/0"' in html and 'data-view="t/dpcr/0"' in html


def test_every_node_of_the_tree_has_its_own_view(gen, analyses):
    """A node without a view is a dead click."""
    import re
    html = report.interactive_html({"main": [gen]}, "Projekt", analyses=analyses)
    # the language panes are at the end of the file, after the top bar with the same markers
    pane = html[html.rindex('data-lang="pl"'):html.rindex('data-lang="en"')]
    nav = set(re.findall(r'class="nav[^"]*" data-view="([^"]+)"', pane))
    views = set(re.findall(r'class="view[^"]*" data-view="([^"]+)"', pane))
    assert nav and nav <= views, f"punkty bez widoku: {sorted(nav - views)}"


def test_both_language_versions_are_in_one_file(gen):
    html = report.interactive_html({"main": [gen]}, "Projekt")
    assert html.count('class="pane') == 2
    assert "Podsumowanie" in html and "Summary" in html
    assert 'data-setlang="pl"' in html and 'data-setlang="en"' in html


def test_the_program_language_does_not_change_after_making_a_report(gen):
    """The report renders in both languages — on the way out the setting is to stay."""
    try:
        i18n.set_lang("en")
        report.interactive_html({"main": [gen]}, "Projekt")
        assert i18n.LANG == "en"
    finally:
        i18n.set_lang("pl")


def test_the_gene_report_has_the_switch_too(gen):
    html = report.gene_html(gen, link_index=False)
    assert html.count('class="pane') == 2
    assert "raport genu" in html and "gene report" in html   # the title = the name of the PDF file


# ── the tool analyses in the report ─────────────────────────────────────────
def test_an_analysis_shows_the_input_the_settings_and_the_result(analyses):
    html = report.analysis_html(analyses["oligo"][0])
    assert "Wejście" in html and "Ustawienia" in html and "Wynik" in html
    assert "AGTTCCATCACCCTAAGTAACCG" in html
    assert "Tm w warunkach reakcji" in html


def test_an_analysis_in_english(analyses):
    try:
        i18n.set_lang("en")
        html = report.analysis_html(analyses["dpcr"][0])
        assert "Positive partitions" in html and "Concentration" in html
        assert "kopii" not in html
    finally:
        i18n.set_lang("pl")


def test_numbers_do_not_get_a_comma_as_a_thousands_separator():
    """Po polsku „2,941” znaczy 2,941 — a nie 2941."""
    env = R.envelope("dpcr", {}, {}, {"copies_per_ul": 50000.0})
    html = report.analysis_html(env)
    assert "50,000" not in html


def test_the_notes_keep_the_links_to_the_sources(analyses):
    html = report.analysis_html(analyses["dpcr"][0])
    assert "refl" in html, "numer źródła w uwadze ma być odnośnikiem"


# ── wydruk ──────────────────────────────────────────────────────────────────
def test_the_printout_covers_the_whole_report_and_not_the_visible_view(gen, analyses):
    html = report.interactive_html({"main": [gen]}, "Projekt", analyses=analyses)
    assert ".view.hide" in report.PRINT_CSS and "display:block!important" in report.PRINT_CSS
    assert html.count('class="view hide"') >= 1


def test_the_printout_hides_the_other_language(gen):
    """Otherwise the PDF would have everything twice."""
    assert ".pane.hide{display:none!important}" in report.PRINT_CSS.replace("\n", "")


def test_the_gene_report_has_the_disclaimer_on_the_first_page_too(gen):
    """A single report goes outside the program too — a disclaimer in the footer
    alone would land on the last page of the PDF."""
    html = report.gene_html(gen, link_index=False)
    assert 'class="cover"' in html
    cover = html[html.index('class="cover"'):html.index('class="wrap"')]
    assert "nie ponosi odpowiedzialności" in cover
    assert "TESTG" in cover


# ── the report of a standalone tool's set ───────────────────────────────────
@pytest.fixture
def env_():
    from gyracore_primer.assays import results as R
    return R.envelope("methyl", {"seq": "ACGT" * 40}, {"strand": "top"},
                      {"bsp": {"product_bp": 498, "cpg": 24}}, label="GAPDH",
                      project={"name": "Ekspresja GAPDH", "created": "2026-12-02 10:16"})


def test_the_set_report_has_both_language_versions_and_the_printout(env_):
    html = report.run_html("methyl", "Promotor GAPDH", [env_, env_])
    assert 'data-lang="pl"' in html and 'data-lang="en"' in html
    assert "Raport zestawu" in html and "Set report" in html
    assert "Metylacja" in html and "Methylation" in html
    assert 'data-print="all"' in html                 # the PDF is made from the printout
    assert html.count('class="cover"') == 2           # the cover in every language version


def test_the_set_report_has_the_disclaimer_on_the_cover(env_):
    html = report.run_html("methyl", "Promotor GAPDH", [env_])
    cover = html[html.index('class="cover"'):html.index('class="app"')]
    assert "nie ponosi odpowiedzialności" in cover
    assert "Promotor GAPDH" in cover


def test_the_set_report_records_the_project(env_):
    pr = {"name": "Ekspresja GAPDH", "created": "2026-12-02 10:16"}
    html = report.run_html("methyl", "Promotor GAPDH", [env_], pr)
    assert "Projekt: Ekspresja GAPDH (2026-12-02 10:16)" in html
    assert "Project: Ekspresja GAPDH" in html
    # without a project — not a word about a project on the cover
    no_project = report.run_html("methyl", "Promotor GAPDH", [env_])
    assert "Ekspresja GAPDH" not in no_project[:no_project.index('class="app"')]


def test_the_set_report_is_saved_beside_the_analyses(tmp_path, env_):
    from gyracore_primer.assays import results as R
    folder = str(tmp_path / "Promotor")
    R.save(env_, R.unique_path(folder, R.suggest_name("methyl", "GAPDH")))
    path = report.run_report(folder, "methyl", "Promotor")
    assert path == os.path.join(folder, "report.html")
    assert "Promotor" in open(path, encoding="utf-8").read()


def test_an_empty_set_does_not_pretend_to_be_a_report(tmp_path):
    with pytest.raises(ValueError):
        report.run_report(str(tmp_path / "pusto"), "methyl", "Pusty")
