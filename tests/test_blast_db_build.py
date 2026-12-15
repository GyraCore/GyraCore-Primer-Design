# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""Building a BLAST database on Windows: a file, not a pipe.

The FASTA used to be fed into makeblastdb's standard input. That works on Linux
and macOS; on Windows the same call came back as

    BLAST options error: Please provide a database name using -out

although -out was in the command and not empty. makeblastdb prints that message
only when it sees no name at all, so something between the program and
makeblastdb was losing arguments. Windows now gets a file to read, which takes
the pipe out of the question.

The test runs the Windows path on purpose, whatever system it is run on — that
is the only way to see that the database it builds can be read back.
"""

import gzip
import os
import shutil

import pytest

from gyracore_primer.data import datasets

pytestmark = pytest.mark.skipif(not shutil.which("makeblastdb"),
                                reason="brak BLAST+ (makeblastdb)")


def _fasta(path, n=5):
    with gzip.open(path, "wt") as fh:
        for i in range(n):
            fh.write(f">NM_00000{i}.1 test transcript {i}\n" + "ACGT" * 60 + "\n")


def test_the_database_built_from_a_file_can_be_read_back(tmp_path):
    fa = tmp_path / "rna.fna.gz"
    _fasta(str(fa))
    out = str(tmp_path / "blast" / "test_rna")
    stages = []
    made = datasets._build_blast_db_via_file(str(fa), out, "test rna",
                                             lambda m, f: stages.append(m), None)
    assert made == out
    assert datasets.blast_db_exists(made)
    info = datasets.blast_db_info(made)
    assert info and info["sequences"] == 5
    assert datasets.blast_db_has_seqids(made), "no accessions: -parse_seqids did not work"
    assert stages and "gotowa" in stages[-1]


def test_the_unpacked_file_is_not_left_behind(tmp_path):
    fa = tmp_path / "rna.fna.gz"
    _fasta(str(fa))
    out = str(tmp_path / "blast" / "test_rna")
    datasets._build_blast_db_via_file(str(fa), out, "test rna", None, None)
    assert not os.path.exists(out + ".input.fna")


def test_a_failure_says_which_command_failed(tmp_path, monkeypatch):
    """A message from makeblastdb alone cannot be diagnosed from a screenshot."""
    fa = tmp_path / "rna.fna.gz"
    _fasta(str(fa))
    out = str(tmp_path / "blast" / "test_rna")

    class Failed:
        returncode = 1
        stdout = ""
        stderr = "BLAST options error: something"

    monkeypatch.setattr(datasets.proc, "run", lambda *a, **k: Failed())
    with pytest.raises(RuntimeError) as e:
        datasets._build_blast_db_via_file(str(fa), out, "test rna", None, None)
    assert "polecenie:" in str(e.value) and "-out" in str(e.value)
    assert not os.path.exists(out + ".input.fna")


def test_windows_does_not_use_the_pipe(monkeypatch, tmp_path):
    """build_blast_db hands Windows over to the file path."""
    fa = tmp_path / "rna.fna.gz"
    _fasta(str(fa))
    seen = {}
    monkeypatch.setattr(datasets.sys, "platform", "win32")
    monkeypatch.setattr(datasets.shutil, "which", lambda name: "C:\\blast\\" + name)
    monkeypatch.setattr(datasets, "_build_blast_db_via_file",
                        lambda *a, **k: seen.setdefault("called", a[1]))
    datasets.build_blast_db(str(fa), str(tmp_path / "blast" / "db"), "t")
    assert seen.get("called")
