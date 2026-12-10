# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""The standalone tools: named sets of results beside the projects.

Methylation, the oligo analyser, dPCR, cloning and SNP genotyping compute from
whatever is pasted into them — they need no project. Their analyses have a named
place of their own (results/<tool>/<name>/), so that one can come back to them a
week later. The name is optional: an empty field gives a name from the date,
because "paste and compute" is meant to stay quick.
"""

import datetime
import json
import os

import pytest

from gyracore_primer.assays import results as R
from gyracore_primer.data import projects as P
from gyracore_primer.data import runs


@pytest.fixture
def base(tmp_path):
    return str(tmp_path / "results")


def _save(folder, tool="methyl", label="GAPDH"):
    os.makedirs(folder, exist_ok=True)
    env = R.envelope(tool, {"seq": "ACGT"}, {"strand": "top"}, {"ok": True}, label=label)
    path = R.unique_path(folder, R.suggest_name(tool, label))
    R.save(env, path)
    return path


# ── nazwy ───────────────────────────────────────────────────────────────────
def test_the_set_name_works_as_a_folder_name():
    assert runs.safe_name('a/b:c*?"<>|  ') == "a_b_c_"
    assert runs.safe_name("  Test 1 (BSP)  ") == "Test 1 (BSP)"
    assert runs.safe_name("ą ć ż") == "ą ć ż"            # the Polish characters stay
    assert len(runs.safe_name("x" * 200)) == 80


def test_an_empty_field_gives_a_name_from_the_date():
    when = datetime.datetime(2026, 12, 2, 8, 30)
    assert runs.default_name(when) == "2026-12-02_0830"
    assert runs.safe_name("") == runs.UNNAMED == "unnamed"


def test_the_tool_folder_names_are_reserved():
    assert "methylation" in runs.reserved_names()
    assert runs.is_reserved("Methylation")               # whatever the letter case
    assert not runs.is_reserved("Metylacja GAPDH")


# ── zestawy ─────────────────────────────────────────────────────────────────
def test_a_set_is_created_in_the_tool_folder(base):
    path = runs.create(base, "methyl", "Test")
    assert path == os.path.join(base, "methylation", "Test")
    assert os.path.isdir(path)


def test_the_list_of_sets_counts_the_analyses(base):
    _save(runs.create(base, "methyl", "Test"))
    _save(runs.create(base, "methyl", "Test"))
    runs.create(base, "methyl", "Pusty")
    listing = {r["name"]: r["n"] for r in runs.list_runs(base, "methyl")}
    assert listing == {"Test": 2, "Pusty": 0}
    assert runs.n_analyses(base, "methyl") == 2
    assert len(runs.analyses(base, "methyl", "Test")) == 2
    assert runs.n_analyses(base, "oligo") == 0           # a tool with no sets


def test_deleting_a_set_takes_its_analyses_with_it(base):
    path = runs.create(base, "methyl", "Test")
    _save(path)
    assert runs.delete_run(path) == []
    assert not os.path.exists(path)
    assert runs.list_runs(base, "methyl") == []


# ── the projects and the tool folders ───────────────────────────────────────
def test_a_project_cannot_be_named_like_a_tool_folder(base):
    with pytest.raises(ValueError):
        P.create(base, "methylation")
    with pytest.raises(ValueError):
        P.create(base, "Oligo")


def test_tool_sets_are_not_projects(base):
    P.create(base, "Ekspresja GAPDH")
    _save(runs.create(base, "methyl", "Test"))
    assert [p["name"] for p in P.list_projects(base)] == ["Ekspresja GAPDH"]


# ── the link with a project (the reference alone) ───────────────────────────
def test_a_set_remembers_the_project_while_the_project_knows_nothing_of_it(base):
    pr = P.load(P.create(base, "Ekspresja GAPDH"))
    ref = runs.set_project(base, "oligo", "Startery GAPDH", pr)
    assert ref == {"name": "Ekspresja GAPDH", "created": pr["created"]}
    assert runs.project_of(base, "oligo", "Startery GAPDH") == ref
    # nothing about this analysis was added to the project itself
    assert "runs" in P.load(P.project_dir(base, "Ekspresja GAPDH"))
    assert P.analyses(P.project_dir(base, "Ekspresja GAPDH")).get("oligo") in (None, [])


def test_a_project_finds_its_related_sets(base):
    pr = P.load(P.create(base, "Ekspresja GAPDH"))
    another = P.load(P.create(base, "Mysz CpG"))
    _save(runs.create(base, "oligo", "Startery GAPDH"), tool="oligo")
    runs.set_project(base, "oligo", "Startery GAPDH", pr)
    _save(runs.create(base, "methyl", "Promotor"))
    runs.set_project(base, "methyl", "Promotor", another)
    runs.create(base, "snp", "Bez projektu")
    ours = runs.for_project(base, pr)
    assert [(x["tool"], x["name"], x["n"]) for x in ours] == [("oligo", "Startery GAPDH", 1)]
    assert [x["name"] for x in runs.for_project(base, another)] == ["Promotor"]
    assert runs.for_project(base, None) == []


def test_a_project_is_recognized_by_its_name_and_date(base):
    pr = P.load(P.create(base, "Ekspresja GAPDH"))
    runs.set_project(base, "oligo", "Startery", pr)
    ref = runs.project_of(base, "oligo", "Startery")
    assert runs.same_project(ref, pr)
    # a project deleted and created again under the same name is a different project
    assert not runs.same_project(ref, {"name": "Ekspresja GAPDH",
                                       "created": "2000-01-01 00:00"})
    # the date alone is not enough: two projects from the same minute are not one project
    assert not runs.same_project(ref, {"name": "Mysz CpG", "created": pr["created"]})


def test_deleting_a_project_does_not_touch_a_related_set(base):
    pr = P.load(P.create(base, "Ekspresja GAPDH"))
    _save(runs.create(base, "oligo", "Startery GAPDH"), tool="oligo")
    runs.set_project(base, "oligo", "Startery GAPDH", pr)
    P.delete_project(P.project_dir(base, "Ekspresja GAPDH"))
    assert [x["name"] for x in runs.list_runs(base, "oligo")] == ["Startery GAPDH"]
    # the set still knows what it was about — even when the project is gone
    assert runs.project_of(base, "oligo", "Startery GAPDH")["created"] == pr["created"]


def test_the_set_description_does_not_count_as_an_analysis(base):
    runs.set_project(base, "methyl", "Test", {"name": "P", "created": "2026-01-01 00:00"})
    assert runs.list_runs(base, "methyl")[0]["n"] == 0


def test_an_old_unnamed_folder_gets_the_english_name(tmp_path):
    """The folder `bez-nazwy/` from version <= 4.6.5 becomes `unnamed/` (4.6.6).

    The rule from CLAUDE.md: the folders the program creates have English names,
    and a change to the name of anything the program creates goes through
    `data/migrate.py`.
    """
    from gyracore_primer.data import migrate
    app = tmp_path / "app"
    old = app / "results" / "methylation" / "bez-nazwy"
    old.mkdir(parents=True)
    (old / runs.META).write_text('{"name": "bez-nazwy", "runs": []}', encoding="utf-8")
    migrate.migrate(str(app), str(app / "settings.json"))
    new = app / "results" / "methylation" / "unnamed"
    assert new.is_dir() and not old.exists()
    assert json.loads((new / runs.META).read_text(encoding="utf-8"))["name"] == "unnamed"
