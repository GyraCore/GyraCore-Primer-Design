# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""The project as the owner of the analyses: creating it, the dates, the list of analyses.

A project is created before anything is computed and remembers when it was
created and when something happened in it. Without that the list of projects does
not say what one was working on last.
"""

import json
import os

import pytest

from gyracore_primer.assays import results as R
from gyracore_primer.data import projects as P


@pytest.fixture
def base(tmp_path):
    return str(tmp_path / "results")


# ── creating ────────────────────────────────────────────────────────────────
def test_a_project_is_created_empty_with_dates(base):
    path = P.create(base, "Ekspresja GAPDH")
    meta = P.load(path)
    assert meta["name"] == "Ekspresja GAPDH"
    assert meta["created"] and meta["updated"]
    assert meta["program_version"]
    assert meta["runs"] == [] and meta["queries"] == []


def test_an_empty_name_is_rejected(base):
    for bad_ in ("", "   ", None):
        with pytest.raises(ValueError, match="nazwę"):
            P.create(base, bad_)


def test_a_taken_name_is_reported(base):
    P.create(base, "Projekt A")
    with pytest.raises(ValueError, match="już istnieje"):
        P.create(base, "Projekt A")


def test_the_project_name_becomes_a_safe_folder_name(base):
    """The name is given by the user, so it can contain anything — the folder has to be creatable."""
    path = P.create(base, 'gen/ABC: wariant *1?')
    assert os.path.isdir(path)
    assert not set(os.path.basename(path)) & set('/\\:*?"<>|')
    assert P.load(path)["name"] == 'gen/ABC: wariant *1?'   # the full name stays in the file


# ── daty i historia zmian ───────────────────────────────────────────────────
@pytest.mark.parametrize("name", ["..", ".", "...", "..  ", " . "])
def test_a_name_leading_out_of_the_projects_folder_is_rejected(base, name):
    """`create(base, "..")` must not save a project in the projects folder itself.

    The sanitising strips the dots, so ".." leaves an empty name, and
    `os.path.join` with an empty name returns `base` alone — the project would
    then overwrite the folder of all the projects. An error has to come out, not a
    silent save one level up.
    """
    os.makedirs(base, exist_ok=True)
    with pytest.raises(ValueError):
        P.create(base, name)
    assert not os.path.exists(os.path.join(base, "project.json"))


def test_a_change_in_the_project_is_recorded(base):
    path = P.create(base, "Projekt B")
    created = P.load(path)["created"]
    P.touch(path, "oligo")
    meta = P.load(path)
    assert meta["created"] == created          # the creation date does not change
    assert meta["activity"] and meta["activity"][-1]["what"] == "oligo"


def test_the_same_action_does_not_multiply_entries(base):
    path = P.create(base, "Projekt C")
    for _ in range(5):
        P.touch(path, "oligo")
    assert len([h for h in P.load(path)["activity"] if h["what"] == "oligo"]) == 1


def test_touching_a_nonexistent_project_does_not_crash(base):
    P.touch(os.path.join(base, "nie-ma"), "oligo")       # without an exception


# ── the tool analyses ───────────────────────────────────────────────────────
def _save(path, tool, label):
    env = R.envelope(tool, {"x": 1}, {"profile": "restrykcyjny"}, {"wynik": 1}, label=label)
    return R.save(env, os.path.join(P.tools_dir(path, tool), R.suggest_name(tool, label)))


def test_the_analyses_folder_is_in_english(base):
    path = P.create(base, "Projekt D")
    assert P.tools_dir(path).endswith(os.path.join("tools"))
    assert P.tools_dir(path, "oligo").endswith(os.path.join("tools", "oligo"))


def test_the_list_of_analyses_shows_only_what_is_there(base):
    path = P.create(base, "Projekt E")
    assert P.analyses(path) == {}
    _save(path, "oligo", "A")
    _save(path, "oligo", "B")
    _save(path, "dpcr", "C")
    a = P.analyses(path)
    assert set(a) == {"oligo", "dpcr"}
    assert len(a["oligo"]) == 2 and len(a["dpcr"]) == 1
    assert P.n_analyses(path) == 3


def test_several_analyses_of_the_same_kind(base):
    """Five checked oligos are five analyses in one project, not one overwritten."""
    path = P.create(base, "Projekt F")
    import datetime
    for i in range(5):
        env = R.envelope("oligo", {"i": i}, {}, {"nr": i}, label=f"oligo{i}")
        when = datetime.datetime(2026, 11, 27, 10, i)
        R.save(env, os.path.join(P.tools_dir(path, "oligo"),
                                 R.suggest_name("oligo", f"oligo{i}", when)))
    assert len(P.analyses(path)["oligo"]) == 5


# ── the list of projects ────────────────────────────────────────────────────
def test_a_project_with_analyses_alone_is_on_the_list(base):
    """A project in which only an oligo was checked, without any primer design, is
    a project too — earlier the list showed only the folders with primer
    results."""
    path = P.create(base, "Tylko oligo")
    _save(path, "oligo", "A")
    lst = P.list_projects(base)
    assert [x["name"] for x in lst] == ["Tylko oligo"]
    assert lst[0]["n_analyses"] == 1
    assert lst[0]["n_genes"] == 0


def test_the_list_gives_the_dates_and_the_number_of_analyses(base):
    p1 = P.create(base, "Pierwszy")
    _save(p1, "dpcr", "x")
    P.touch(p1, "dpcr")
    lst = P.list_projects(base)
    rec = next(x for x in lst if x["name"] == "Pierwszy")
    assert rec["created"] and rec["updated"]
    assert rec["n_analyses"] == 1
    assert rec["activity"][-1]["what"] == "dpcr"


def test_a_list_from_an_empty_folder(base):
    assert P.list_projects(base) == []
    assert P.list_projects("") == []


def test_project_json_is_readable_json(base):
    path = P.create(base, "Czytelny")
    with open(os.path.join(path, P.META), encoding="utf-8") as fh:
        assert json.load(fh)["name"] == "Czytelny"


# ══════════════════════════════════════════════════════════════════════════════
#  DANE REFERENCYJNE PROJEKTU
# ══════════════════════════════════════════════════════════════════════════════
@pytest.fixture
def saved_data(tmp_path):
    """A project computed on a 2025 release whose files are still there."""
    folder = tmp_path / "organisms" / "Homo_sapiens" / "GRCh38_2025"
    folder.mkdir(parents=True)
    (folder / "index.json").write_text("{}", encoding="utf-8")
    org = {"name": "Homo sapiens", "species": "Homo_sapiens",
           "slug": "Homo_sapiens/GRCh38_2025", "release": "2025", "assembly": "GCF_1"}
    cfg = {"source": "local", "local_folder": str(folder),
           "local_index": str(folder / "index.json"), "blast_db": str(folder / "rna")}
    return P.data_binding(org, cfg, "Homo sapiens: GRCh38, NCBI RefSeq 2025"), folder


def test_a_project_remembers_what_it_computed_on(saved_data):
    """The name of the organism alone is not enough — a year later one needs to know which release."""
    d, _ = saved_data
    assert d["organism"] == "Homo sapiens"
    assert "2025" in d["data_version"]
    assert d["index"].endswith("index.json")
    assert d["org"]["slug"] == "Homo_sapiens/GRCh38_2025"   # the full profile, for reproducing


def test_the_same_data_means_no_question(saved_data):
    d, _ = saved_data
    assert P.data_state(d, d) == "same"


def test_newer_data_with_the_old_kept_gives_a_choice(saved_data):
    """The data is kept by release, so the old one is usually still on the disk."""
    d, _ = saved_data
    new_ = dict(d, data_version="Homo sapiens: GRCh38, NCBI RefSeq 2026")
    assert P.data_state(d, new_) == "changed"
    assert P.data_differences(d, new_) == [
        "wersja danych: Homo sapiens: GRCh38, NCBI RefSeq 2025 → "
        "Homo sapiens: GRCh38, NCBI RefSeq 2026"]


def test_deleted_project_data_is_recognized(saved_data):
    """The program is to say so plainly, and not quietly compute on something else."""
    d, folder = saved_data
    (folder / "index.json").unlink()
    new_ = dict(d, data_version="Homo sapiens: GRCh38, NCBI RefSeq 2026")
    assert P.data_state(d, new_) == "missing"
    assert P.data_available(d) is False


def test_a_project_without_saved_data_does_not_ask():
    """Projects from before this version have nothing to restore."""
    assert P.data_state({}, {"data_version": "cokolwiek"}) == "none"


def test_the_online_data_of_an_old_project_is_always_available(saved_data):
    """Projects computed before 4.0.0 straight from NCBI have no files on the
    disk, so there is nothing to look for — and they must not be called "data
    missing"."""
    d, folder = saved_data
    (folder / "index.json").unlink()
    assert P.data_available(dict(d, source="online")) is True


def test_the_data_is_saved_to_and_read_from_the_project(tmp_path, saved_data):
    d, _ = saved_data
    path = P.create(str(tmp_path / "base"), "Projekt z danymi")
    P.set_data(path, d)
    assert P.data_of(path)["data_version"] == d["data_version"]


def test_a_run_saves_the_data_and_the_history(tmp_path, saved_data):
    """Every run records what it computed on — also when the project has moved to a newer release."""
    d, _ = saved_data
    path = P.create(str(tmp_path / "base"), "Projekt")
    P.save_after_run(path, "Projekt", {}, [("GAPDH",)], "3.9.1", ["main"], data=d)
    new_ = dict(d, data_version="Homo sapiens: GRCh38, NCBI RefSeq 2026")
    P.save_after_run(path, "Projekt", {}, [("ACTB",)], "3.9.1", ["main"], data=new_)
    meta = P.load(path)
    assert meta["data"]["data_version"].endswith("2026")      # projekt idzie za ostatnim
    assert [r.get("data_version", "")[-4:] for r in meta["runs"]] == ["2025", "2026"]


def test_the_program_opens_on_the_projects_when_there_are_any(tmp_path):
    base = str(tmp_path / "projekty")
    assert P.start_page(base) == "about"        # pusto — najpierw „O programie”
    P.create(base, "Pierwszy")
    assert P.start_page(base) == "project"


def test_an_unreachable_projects_folder_does_not_change_the_entrance(tmp_path):
    """When the folder cannot be read, the entrance stays as usual."""
    file_ = tmp_path / "to-nie-folder"
    file_.write_text("x", encoding="utf-8")
    assert P.start_page(str(file_)) in ("project", "about")
