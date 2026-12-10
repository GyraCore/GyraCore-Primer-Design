# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""The reviewer pack: the code, the calls, the thresholds and the sources.

The pack is meant to prove what computed the result, so the most important test
is this one: the call written out in the pack, run once again, gives exactly the
same result the analysis saved. If the two ever drifted apart, the reviewer
would get a call that computes something else — and this test will not let that
through.
"""
import ast
import json
import os

import pytest

from gyracore_primer import audit, i18n, report
from gyracore_primer.assays import results as R

LAB = {"lab_mg": 3.0, "lab_primer_nm": 500.0, "lab_dntp": 0.8, "lab_mv": 50.0}
SEQ = ("GACCTTGTGTGTAGTATTGCCTGAGACCTTGTTTATATGTGCTGGTGTCTTTGATGCCATGCAATGTGGTT"
       "GAAATACCTACCCACCCATGGGTTGAGGAAGATACCATTGAACTTTACCACTTTGTTGGAGTGGACCCTCC"
       "CAAGAATAAGGCCAGTGGAATGCTGCTCCTGACCTGCTGTTGGATTGGCAGTTTAGGAGACTCTTCAGCCT"
       "CCTTGTGGTCAACATGGATGATTGTGTGTATCCTTGCTGGACTGCATAGCATTGTCAACTGTAGGTCAGGG"
       "GTGACTGACAATGTATCTCGAGCTCTAGGGCGGGGAGCGAGGGAACGGGCAACCCCTTGCTACTGCCGGAC"
       "CCCCGGATTCCGGGTCCCGCTGACCGTAGGATACTCTGAAAGGAAGTTCCGCCAGATGGTCTGGCGCCCGC"
       "ACGTCGCAGGTTGGTTCCGGCCGGACAGCAGCGTAACTTGGGGGGCGTGTGACCAGCCGGGCTACACGCCT"
       "GTCCCCCACCTTCAGGCAGTGATAGTATCCCCCCACCTTTGC")


def _env(tool, inp, settings, result, label=""):
    return R.envelope(tool, inp, settings, result, label=label)


@pytest.mark.parametrize("tool", audit.TOOLS)
def test_code_is_read_from_the_program(tool):
    """The code excerpts come from live functions — with the file and the line number."""
    ex = audit.excerpts(tool)
    assert ex, f"brak fragmentów kodu dla {tool}"
    for e in ex:
        assert e["file"].startswith("gyracore_primer/")
        assert e["line"] > 0 and e["lines"] > 0
        assert "def " in e["code"]
        assert os.path.isfile(os.path.join(os.path.dirname(os.path.dirname(
            os.path.abspath(audit.__file__))), e["file"]))


def test_thresholds_are_read_from_the_constants():
    """The thresholds are not written out by hand — the value in the pack is the value in the module."""
    from gyracore_primer.assays import methyl
    rows = {r["name"]: r["value"] for r in audit.limits("methyl")}
    assert rows["CGI_WIN"] == str(methyl.CGI_WIN)
    assert rows["BSP_TM"] == "50 – 62"
    assert audit.limits("dpcr")[0]["name"] == "Z95"


def test_design_thresholds_come_from_the_profile():
    """Primer design: the thresholds come from the argument set of the chosen profile."""
    env = {"settings": {"profile": "standard"}}
    rows = {r["name"]: r["value"] for r in audit.limits("design", env)}
    assert rows["profile"] == "standard"
    assert rows["max_3prime_pairs"] == "2"          # profil standard (restrykcyjny: 3)
    assert rows["max_hairpin_tm"] == "45"


def test_the_sequence_in_the_call_is_complete():
    """A shortened sequence would compute something else — the call must carry all of it."""
    literal_ = audit.seq_literal(SEQ)
    val = ast.literal_eval(literal_)                      # a literal, so no `eval`
    assert val == SEQ


@pytest.mark.parametrize("tool,inp,settings", [
    ("oligo", {"seqs": ["ACGTTGCAAGCTTGCAAGCT"], "kinds": ["primer"]},
     {"profile": "restrykcyjny", "lab": LAB}),
    ("methyl", {"text": SEQ},
     {"kinds": ["bsp"], "strand": "top",
      "limits": {"bsp": ["150", "500"], "msp": ["80", "250"], "mshrm": ["80", "160"]},
      "lab": LAB}),
    ("snp", {"rs": "", "text": "ACGT"},
     {"kinds": ["arms"], "mismatch": True,
      "limits": {"arms": ["90", "400"], "hrm": ["50", "120"]},
      "organism": "Homo sapiens", "lab": LAB}),
    ("cloning", {"query": "", "text": "ATGGCTAGCTAG"},
     {"enz_f": "EcoRI", "enz_r": "BamHI", "extra_f": "", "extra_r": "",
      "keep_stop": True, "keep_frame": True, "guard_n": "6", "sanger": False,
      "read_usable": "700", "both_strands": False, "lab": LAB}),
    ("dpcr", {"kind": "conc", "positives": "4800", "partitions": "20000",
              "dilution": "1.0", "sample_ul": "", "amplicon": ""},
     {"partition_nl": "0.85", "partitions": "20000"}),
])
def test_the_call_is_valid_python(tool, inp, settings):
    """The call from the pack has to compile — the reviewer is meant to paste it."""
    env = _env(tool, inp, settings, {"x": 1})
    calls = audit.calls(tool, env)
    assert calls
    for c in calls:
        compile(c["code"], "<pack>", "exec")


def test_the_dpcr_call_computes_the_same():
    """The most important one: run again it gives exactly the same result."""
    from gyracore_primer.assays import dpcr
    res = dpcr.concentration(4800, 20000, 0.85, 1.0, None)
    env = _env("dpcr", {"kind": "conc", "positives": "4800", "partitions": "20000",
                        "dilution": "1.0", "sample_ul": "", "amplicon": ""},
               {"partition_nl": "0.85", "partitions": "20000"}, res)
    ns = {}
    exec(compile(audit.calls("dpcr", env)[0]["code"], "<pack>", "exec"), ns)  # noqa: S102
    assert json.dumps(ns["res"], sort_keys=True) == json.dumps(res, sort_keys=True)


def test_the_oligo_call_computes_the_same():
    oligo = pytest.importorskip("gyracore_primer.assays.oligo")
    pytest.importorskip("primer3")
    seqs, kinds = ["ACGTTGCAAGCTTGCAAGCTGA"], ["primer"]
    res = oligo.analyze(seqs, kinds, LAB, "restrykcyjny")
    env = _env("oligo", {"seqs": seqs, "kinds": kinds},
               {"profile": "restrykcyjny", "lab": LAB}, res)
    ns = {}
    exec(compile(audit.calls("oligo", env)[0]["code"], "<pack>", "exec"), ns)  # noqa: S102
    assert json.dumps(ns["res"], sort_keys=True) == json.dumps(res, sort_keys=True)


def test_sources_have_full_entries():
    """A number without an entry is not a citation — the reviewer is to get the full entry."""
    refs = audit.refs("methyl")
    assert refs
    tags = [t for t, _r in refs]
    assert "[57]" in tags                            # Herman 1996, MSP
    for _t, r in refs:
        assert len(r) > 30 and any(c.isdigit() for c in r)


def test_the_html_pack_has_every_part():
    env = _env("dpcr", {"kind": "conc", "positives": "4800", "partitions": "20000",
                        "dilution": "1.0", "sample_ul": "", "amplicon": ""},
               {"partition_nl": "0.85", "partitions": "20000"},
               {"copies_per_ul": 1.0}, label="concentration")
    html = report.audit_html("dpcr", "zestaw", [env])
    assert html.startswith("<!DOCTYPE html>")
    assert 'data-lang="pl"' in html and 'data-lang="en"' in html
    assert "dpcr.concentration(" in html
    assert "def concentration(" in html              # the code that computes
    assert "Wilson" in html or "Wilsona" in html     # the method description from the module
    assert "dMIQE" in html                           # the full citation
    assert i18n.LANG in ("pl", "en")                 # the language is back where it was


def test_the_project_pack_from_primers_json(tmp_path):
    """Primer design has no envelopes — the pack builds them from primers.json."""
    gdir = tmp_path / "GAPDH"
    gdir.mkdir()
    (gdir / "primers.json").write_text(json.dumps({
        "symbol": "GAPDH", "mode": "main", "mode_label": "wariant główny",
        "organism": "Homo sapiens", "profile": "restrykcyjny",
        "lab": {"mg": 3.0, "primer_nm": 500.0, "dntp": 0.8, "mv": 50.0, "ta": 60.0},
        "data_version": "GRCh38", "program_version": "0.0.0",
        "generated": "2026-12-03 10:00", "toolchain": {"primer3-py": "2.4.0"},
        "pairs": []}, ensure_ascii=False), encoding="utf-8")
    html = report.design_audit_html(str(tmp_path), "Projekt")
    assert "eng.run_batch(" in html
    assert "blastn" in html                          # the specificity check command
    assert "GAPDH" in html


def test_a_pack_without_analyses_is_not_created(tmp_path):
    with pytest.raises(ValueError):
        report.audit_report(str(tmp_path), "dpcr", "pusty")
