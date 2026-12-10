# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""Saving and reproducing the results of the extra tools.

The most important one is `compare()`: merely keeping the file is not yet the
reproduction of a result. Only comparing what was saved with what is computed now
says whether the result can be repeated — and where to look for the cause when it
cannot.
"""

import json
import os

import pytest

from gyracore_primer.assays import results as R


@pytest.fixture
def env():
    return R.envelope("oligo",
                      inp={"seqs": ["ACGTACGTACGTACGTACGT"], "kinds": ["primer"]},
                      settings={"profile": "restrykcyjny", "lab_mg": 3.0},
                      result={"oligos": [{"seq": "ACGTACGTACGTACGTACGT", "tm_lab": 58.4}],
                              "pair": None},
                      refs=[("[3]", "Primer3")], label="GAPDH")


# ── koperta ─────────────────────────────────────────────────────────────────
def test_the_envelope_has_everything_needed_to_reproduce(env):
    for k in ("schema", "tool", "program", "saved", "toolchain", "input", "settings",
              "result", "references"):
        assert k in env, f"brak pola {k}"
    assert env["tool"] == "oligo"
    assert env["toolchain"]["primer3-py"], "brak wersji primer3-py"


def test_an_unknown_tool_is_rejected():
    with pytest.raises(ValueError, match="nieznane"):
        R.envelope("nie-ma-takiego", {}, {}, {})


# ── zapis i odczyt ──────────────────────────────────────────────────────────
def test_saving_and_reading_back(tmp_path, env):
    p = str(tmp_path / ("w" + R.EXT))
    R.save(env, p)
    assert R.load(p, "oligo")["result"] == env["result"]


def test_saving_leaves_no_temporary_file(tmp_path, env):
    p = str(tmp_path / ("w" + R.EXT))
    R.save(env, p)
    assert not os.path.exists(p + ".part")
    assert json.load(open(p, encoding="utf-8"))["tool"] == "oligo"


def test_saving_creates_the_missing_folders(tmp_path, env):
    p = str(tmp_path / "a" / "b" / ("w" + R.EXT))
    R.save(env, p)
    assert os.path.exists(p)


def test_loading_another_tools_result_is_reported(tmp_path, env):
    """Without this the Sanger form would be filled with the oligo analyser's fields."""
    p = str(tmp_path / ("w" + R.EXT))
    R.save(env, p)
    with pytest.raises(ValueError, match="innego narzędzia"):
        R.load(p, "sanger")


def test_a_newer_format_is_reported(tmp_path, env):
    env["schema"] = R.SCHEMA + 1
    p = str(tmp_path / ("w" + R.EXT))
    R.save(env, p)
    with pytest.raises(ValueError, match="nowszą"):
        R.load(p)


def test_a_file_that_is_not_ours_is_reported(tmp_path):
    p = tmp_path / ("obcy" + R.EXT)
    p.write_text('{"cokolwiek": 1}', encoding="utf-8")
    with pytest.raises(ValueError, match="nie jest zapisany wynik"):
        R.load(str(p))


# ── where the files land ────────────────────────────────────────────────────
def test_with_a_project_open_the_save_goes_into_the_project():
    assert R.default_dir("results/moj-projekt", "results") == \
        os.path.join("results/moj-projekt", "tools")


def test_without_a_project_the_save_goes_beside_the_results():
    assert R.default_dir("", "results") == os.path.join("results", "tools")


def test_the_file_name_is_readable_and_safe():
    import datetime
    when = datetime.datetime(2026, 11, 27, 14, 2)
    assert R.suggest_name("oligo", "GAPDH", when) == "oligo-GAPDH-20261127-140200" + R.EXT
    # the characters that break file names must not get through
    name = R.suggest_name("snp", 'a/b\\c:*?"<>|d', when)
    assert not set(name) & set('/\\:*?"<>|')


def test_two_analyses_in_the_same_minute_are_two_files(tmp_path, env):
    """The second analysis must not overwrite the first.

    The file name carries the time in it; with a resolution of one minute two
    checks in a row landed in the same file and one of them disappeared. The
    seconds settle that in practice, and unique_path() closes the case where even
    that is not enough.
    """
    folder = str(tmp_path)
    p1 = R.save(env, R.unique_path(folder, R.suggest_name("oligo", "A")))
    p2 = R.save(env, R.unique_path(folder, os.path.basename(p1)))
    assert p1 != p2
    assert os.path.exists(p1) and os.path.exists(p2)
    assert len(R.listing(folder)) == 2


def test_the_file_name_has_seconds():
    import datetime
    when = datetime.datetime(2026, 11, 27, 14, 2, 37)
    assert R.suggest_name("oligo", "A", when) == "oligo-A-20261127-140237" + R.EXT


def test_the_list_of_saved_results(tmp_path, env):
    R.save(dict(env, label="A"), str(tmp_path / R.suggest_name("oligo", "A")))
    R.save(dict(env, label="B"), str(tmp_path / R.suggest_name("oligo", "B")))
    (tmp_path / "nie-nasz.txt").write_text("x", encoding="utf-8")
    lst = R.listing(str(tmp_path))
    assert len(lst) == 2
    assert {x["label"] for x in lst} == {"A", "B"}
    assert all(x["tool"] == "oligo" for x in lst)


def test_a_list_from_a_nonexistent_folder_is_an_empty_list():
    assert R.listing("/nie/ma/takiego/folderu") == []


def test_a_damaged_file_does_not_break_the_list(tmp_path, env):
    R.save(env, str(tmp_path / R.suggest_name("oligo", "ok")))
    (tmp_path / ("zepsuty" + R.EXT)).write_text("{to nie json", encoding="utf-8")
    assert len(R.listing(str(tmp_path))) == 1


# ── reproducing: did the same thing come out ────────────────────────────────
def test_the_same_result_means_agreement(env):
    c = R.compare(env, env["result"])
    assert c["same"] is True
    assert c["diff"] == []


def test_the_timestamp_is_not_a_difference(env):
    fresh = json.loads(json.dumps(env["result"]))
    fresh["generated"] = "2030-01-01 00:00"
    assert R.compare(env, fresh)["same"] is True


def test_a_changed_number_is_a_difference(env):
    fresh = json.loads(json.dumps(env["result"]))
    fresh["oligos"][0]["tm_lab"] = 60.1
    c = R.compare(env, fresh)
    assert c["same"] is False
    assert any("tm_lab" in d for d in c["diff"])
    assert "58.4" in c["diff"][0] and "60.1" in c["diff"][0]


def test_a_different_number_of_entries_is_a_difference(env):
    fresh = json.loads(json.dumps(env["result"]))
    fresh["oligos"].append({"seq": "TTTT", "tm_lab": 10.0})
    assert any("liczba pozycji" in d for d in R.compare(env, fresh)["diff"])


def test_a_change_of_the_tool_version_is_shown(env):
    """When the result differs, the first question is: what has changed in the tools."""
    env = json.loads(json.dumps(env))
    env["toolchain"]["primer3-py"] = "0.0.1-stara"
    c = R.compare(env, env["result"])
    assert any("primer3-py" in t for t in c["toolchain"])


def test_the_summary_sentence_says_what_happened(env):
    matching = R.summary(R.compare(env, env["result"]))
    assert "zgadza" in matching

    fresh = json.loads(json.dumps(env["result"]))
    fresh["oligos"][0]["tm_lab"] = 60.1
    other = R.summary(R.compare(env, fresh))
    assert "różni" in other
    # with no change of version the program is to say that the cause lies in the program itself
    assert "w programie" in other


def test_the_sentence_in_english(env):
    txt = R.summary(R.compare(env, env["result"]), en=True)
    assert "matches" in txt


# ══════════════════════════════════════════════════════════════════════════════
#  THE DESCRIPTION OF A SAVED ANALYSIS (THE PROJECT PREVIEW)
# ══════════════════════════════════════════════════════════════════════════════
def test_the_description_shows_the_input_and_the_settings(env):
    """From the description one can see how one analysis differs from another."""
    field_names = dict(R.fields(env))
    assert "seqs" in field_names                      # the input
    assert "profile" in field_names or "lab" in field_names   # ustawienia


def test_the_description_shortens_long_sequences():
    long_ = "ACGT" * 40
    e = R.envelope("oligo", {"seqs": [long_]}, {}, {"oligos": []})
    val = dict(R.fields(e))["seqs"]
    assert len(val) < len(long_) and val.endswith("…")


def test_the_description_skips_empty_fields():
    e = R.envelope("snp", {"rs": "rs1801133", "text": ""}, {"mismatch": False}, {})
    field_names = dict(R.fields(e))
    assert field_names["rs"] == "rs1801133"
    assert "text" not in field_names                  # an empty input only clutters the preview


def test_boolean_values_in_english():
    """In an English window «tak/nie» would be a Polish word in the middle of a result."""
    e = R.envelope("cloning", {"query": "GAPDH"}, {"keep_stop": True, "keep_frame": False},
                   {"orf": {}})
    pl, en = dict(R.fields(e)), dict(R.fields(e, en=True))
    assert pl["keep_stop"] == "tak" and pl["keep_frame"] == "nie"
    assert en["keep_stop"] == "yes" and en["keep_frame"] == "no"


def test_the_description_expands_dicts_and_lists():
    e = R.envelope("oligo", {"kinds": ["primer", "probe"]},
                   {"lab": {"lab_mg": 3.0, "lab_mv": 50.0}}, {"oligos": []})
    field_names = dict(R.fields(e))
    assert field_names["kinds"] == "primer, probe"
    assert "lab_mg=3" in field_names["lab"] and "lab_mv=50" in field_names["lab"]


# ══════════════════════════════════════════════════════════════════════════════
#  THE AUTOMATIC SAVE: THE SAME INPUT DOES NOT MULTIPLY FILES
# ══════════════════════════════════════════════════════════════════════════════
def test_the_same_input_lands_in_the_same_file(tmp_path):
    """The results save themselves once computed — clicking round and round on the
    same input is to overwrite, and not leave dozens of identical files."""
    d = str(tmp_path)
    e1 = R.envelope("oligo", {"seqs": ["ACGT"]}, {"profile": "standard"}, {"n": 1})
    p1 = R.save(e1, R.unique_path(d, R.suggest_name("oligo", "a")))
    e2 = R.envelope("oligo", {"seqs": ["ACGT"]}, {"profile": "standard"}, {"n": 2})
    assert R.same_input_path(d, e2) == p1


def test_a_different_input_starts_a_new_analysis(tmp_path):
    d = str(tmp_path)
    R.save(R.envelope("oligo", {"seqs": ["ACGT"]}, {}, {"n": 1}),
           R.unique_path(d, R.suggest_name("oligo", "a")))
    other = R.envelope("oligo", {"seqs": ["TTTT"]}, {}, {"n": 2})
    assert R.same_input_path(d, other) == ""


def test_different_settings_are_a_new_analysis_too(tmp_path):
    """The same sequence in another profile is a different result — it is to stay beside it."""
    d = str(tmp_path)
    R.save(R.envelope("oligo", {"seqs": ["ACGT"]}, {"profile": "standard"}, {"n": 1}),
           R.unique_path(d, R.suggest_name("oligo", "a")))
    other = R.envelope("oligo", {"seqs": ["ACGT"]}, {"profile": "restrykcyjny"}, {"n": 2})
    assert R.same_input_path(d, other) == ""


def test_another_tools_result_is_not_overwritten(tmp_path):
    d = str(tmp_path)
    R.save(R.envelope("snp", {"rs": "rs1"}, {}, {"n": 1}),
           R.unique_path(d, R.suggest_name("snp", "a")))
    assert R.same_input_path(d, R.envelope("oligo", {"rs": "rs1"}, {}, {"n": 2})) == ""


def test_a_damaged_file_does_not_break_the_save(tmp_path):
    """One unreadable file must not block the saving of the next analysis."""
    d = str(tmp_path)
    (tmp_path / ("zepsuty" + R.EXT)).write_text("{to nie jest json", encoding="utf-8")
    assert R.same_input_path(d, R.envelope("oligo", {"seqs": ["ACGT"]}, {}, {})) == ""


# ── versions: an overwrite keeps the previous result if it differs ───────────
def _env(v=1):
    return R.envelope("methyl", {"seq": "ACGT"}, {"strand": "top"}, {"v": v}, label="GAPDH")


def test_the_same_result_adds_nothing(tmp_path):
    p = R.save(_env(1), str(tmp_path / ("a" + R.EXT)))
    assert R.keep_version(p, _env(1), _env(1)) == ""
    assert R.version_list(p) == []
    assert not os.path.isdir(os.path.join(str(tmp_path), R.VERSIONS))


def test_a_different_result_keeps_the_previous_version(tmp_path):
    old_ = _env(1)
    old_["saved"] = "2026-11-30 08:00"
    p = R.save(old_, str(tmp_path / ("a" + R.EXT)))
    kept = R.keep_version(p, old_, _env(2))
    assert kept and os.path.isfile(kept)
    assert os.path.basename(os.path.dirname(kept)) == R.VERSIONS
    versions = R.version_list(p)
    assert [(v["when"]) for v in versions] == ["2026-11-30 08:00"]
    with open(kept, encoding="utf-8") as fh:
        assert json.load(fh)["result"] == {"v": 1}      # the OLD result was set aside


def test_versions_do_not_count_as_separate_analyses(tmp_path):
    p = R.save(_env(1), str(tmp_path / ("a" + R.EXT)))
    R.keep_version(p, _env(1), _env(2))
    assert [x["file"] for x in R.listing(str(tmp_path))] == ["a" + R.EXT]


def test_a_version_can_be_deleted_but_not_the_result_itself(tmp_path):
    p = R.save(_env(1), str(tmp_path / ("a" + R.EXT)))
    kept = R.keep_version(p, _env(1), _env(2))
    assert R.delete_version(kept) and not os.path.exists(kept)
    assert not R.delete_version(p) and os.path.isfile(p)   # the main save stays


def test_the_differences_between_versions_in_plain_words(tmp_path):
    diff = R.changes(_env(1), _env(2))
    assert any("result.v" in x for x in diff)
    assert R.differs(_env(1), _env(2)) and not R.differs(_env(1), _env(1))
    # the timestamp alone is not a difference
    a, b = _env(1), _env(1)
    b["saved"] = "2030-01-01 00:00"
    assert not R.differs(a, b)
