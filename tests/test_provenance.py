# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""The data record: where the sequences come from and whether they can be recognized later.

Without it the result is irreproducible: a year later it is not known which
version of RefSeq the primers were made on. The SHA-256 sum makes it possible to
check that a file downloaded again is exactly the same file.
"""

import hashlib
import json
import os

import pytest

from gyracore_primer.data import provenance as pv


def test_sha256_agrees_with_the_library(tmp_path):
    p = tmp_path / "plik.fna"
    p.write_bytes(b">seq\nACGTACGTACGT\n" * 500)
    assert pv.sha256(str(p)) == hashlib.sha256(p.read_bytes()).hexdigest()


def test_sha256_tells_files_apart(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    a.write_bytes(b"ACGT")
    b.write_bytes(b"ACGA")
    assert pv.sha256(str(a)) != pv.sha256(str(b))


def test_sha256_reports_progress(tmp_path):
    p = tmp_path / "duzy.fna"
    p.write_bytes(b"A" * (3 * 1024 * 1024))
    seen_ = []
    pv.sha256(str(p), cb=lambda description, frac: seen_.append((description, frac)))
    assert seen_, "brak zgłoszeń postępu dla dużego pliku"
    assert all(o.startswith("SHA-256") for o, _f in seen_)
    assert seen_[-1][1] == pytest.approx(1.0, abs=1e-9)


def _legacy_online(organism, taxid=0):
    """The record of a project computed before version 4.0.0, when the program
    took the sequences straight from NCBI. It no longer computes that way itself,
    but such records lie in old projects and have to be readable and
    describable."""
    return {"schema": 1, "data_version": f"{organism}: NCBI Entrez (online)",
            "organism": organism, "taxid": taxid, "source": "NCBI Entrez (online)",
            "release_known": False, "files": [], "recorded": "2026-01-01 10:00"}


def test_an_old_online_record_says_the_release_is_unknown():
    """A project computed from the network does not know which annotation release
    it got — and that has to be written plainly in its record, after the mode was
    removed as well."""
    rec = _legacy_online("Homo sapiens", 9606)
    assert rec["release_known"] is False
    pl = pv.method_sentence(rec)
    en = pv.method_sentence(rec, en=True)
    assert "online" in pl and "online" in en
    assert "Homo sapiens" in pl and "Homo sapiens" in en


def test_the_methods_sentence_names_the_organism_and_the_source():
    """The sentence goes into the "Methods" section of a paper — it has to carry something concrete."""
    rec = _legacy_online("Mus musculus", 10090)
    pl = pv.method_sentence(rec)
    en = pv.method_sentence(rec, en=True)
    assert "Mus musculus" in pl and "Mus musculus" in en
    assert pl != en
    assert len(pl) > 30 and len(en) > 30


def test_the_project_record_is_saved_and_read_back(tmp_path):
    rec = _legacy_online("Danio rerio", 7955)
    out = str(tmp_path)
    pv.add_to_project(out, rec, mode="main-variant")
    assert os.path.exists(os.path.join(out, pv.PROJECT_NAME))
    loaded = pv.load_project(out)
    assert loaded and loaded[0]["organism"] == "Danio rerio"


def test_the_project_record_does_not_duplicate_the_same_source(tmp_path):
    rec = _legacy_online("Danio rerio", 7955)
    out = str(tmp_path)
    pv.add_to_project(out, rec, mode="main-variant")
    pv.add_to_project(out, rec, mode="main-variant")
    assert len(pv.load_project(out)) == 1


def test_a_missing_record_is_an_empty_list_and_not_an_error(tmp_path):
    assert pv.load_project(str(tmp_path)) == []
    assert pv.load(str(tmp_path)) is None


def test_the_record_is_readable_json(tmp_path):
    rec = _legacy_online("Homo sapiens", 9606)
    out = str(tmp_path)
    pv.add_to_project(out, rec)
    with open(os.path.join(out, pv.PROJECT_NAME), encoding="utf-8") as fh:
        data = json.load(fh)
    assert isinstance(data, (list, dict))


def test_the_blast_version_is_text_or_empty():
    """The BLAST+ version goes into the record; when it is missing, it is to be empty, not an exception."""
    v = pv.blast_version()
    assert isinstance(v, str)
