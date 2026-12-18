# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""A space in the folder name must not stop BLAST+.

The program's data folder on Windows is "%LOCALAPPDATA%\\GyraCore Primer
Design" — it always has a space. NCBI's programs there do not cope with a space
in an argument: makeblastdb answered "Please provide a database name using
-out" with -out in the command, quoted exactly as Windows wants it. Every
BLAST+ call was hitting the same wall, so on that machine the databases could
neither be built nor read.

The arguments carry bare names now and the folder is the working directory.
These checks are what would have caught it: no argument handed to BLAST+ may
contain a space, and the whole path — build, read back, accessions — has to
work from a folder whose name has one.
"""

import gzip
import os
import shutil

import pytest

from gyracore_primer.data import datasets
from gyracore_primer.system import blast

HAVE_BLAST = bool(shutil.which("makeblastdb") and shutil.which("blastdbcmd"))
needs_blast = pytest.mark.skipif(not HAVE_BLAST, reason="brak BLAST+")


def _fasta(path, n=5):
    with gzip.open(path, "wt") as fh:
        for i in range(n):
            fh.write(f">NM_00000{i}.1 test transcript {i}\n" + "ACGT" * 60 + "\n")


def test_a_path_is_split_into_a_folder_and_a_bare_name():
    where, name = blast.local(os.path.join("/home", "My Data", "blast", "db_rna"))
    assert name == "db_rna" and where.endswith(os.path.join("My Data", "blast"))
    assert blast.local("db_rna") == ("", "db_rna"), "a bare name has no folder to go to"


def test_a_title_keeps_no_whitespace():
    assert " " not in blast.safe_title("RefSeq RNA Homo sapiens GRCh38.p14 (GyraCore)")


@needs_blast
def test_nothing_handed_to_makeblastdb_contains_a_space(tmp_path, monkeypatch):
    folder = tmp_path / "GyraCore Primer Design" / "blast"
    folder.mkdir(parents=True)
    fa = tmp_path / "rna.fna.gz"
    _fasta(str(fa))
    seen = {}
    real = datasets.proc.run

    def watched(cmd, **kw):
        if cmd and cmd[0] == "makeblastdb":
            seen["cmd"], seen["cwd"] = list(cmd), kw.get("cwd")
        return real(cmd, **kw)

    monkeypatch.setattr(datasets.proc, "run", watched)
    datasets._build_blast_db_via_file(str(fa), str(folder / "db_rna"),
                                      "RefSeq RNA Homo sapiens (GyraCore)", None, None)
    assert seen, "makeblastdb was not run"
    bad = [x for x in seen["cmd"] if " " in x]
    assert not bad, f"these arguments carry a space: {bad}"
    assert seen["cwd"] == str(folder), "it did not run in the database's folder"


@needs_blast
def test_a_database_in_a_folder_with_a_space_builds_and_reads_back(tmp_path):
    folder = tmp_path / "GyraCore Primer Design" / "blast"
    folder.mkdir(parents=True)
    fa = tmp_path / "rna.fna.gz"
    _fasta(str(fa))
    db = str(folder / "db_rna")
    datasets._build_blast_db_via_file(str(fa), db, "RefSeq RNA (GyraCore)", None, None)
    assert datasets.blast_db_exists(db)
    info = datasets.blast_db_info(db)
    assert info and info["sequences"] == 5, f"blastdbcmd could not read it: {info}"
    assert datasets.blast_db_has_seqids(db), "no accessions — blastdbcmd read nothing"


@needs_blast
def test_a_search_runs_against_a_database_in_such_a_folder(tmp_path):
    """The off-target check: the part that failed first on that machine."""
    folder = tmp_path / "GyraCore Primer Design" / "blast"
    folder.mkdir(parents=True)
    fa = tmp_path / "rna.fna.gz"
    _fasta(str(fa))
    db = str(folder / "db_rna")
    datasets._build_blast_db_via_file(str(fa), db, "RefSeq RNA", None, None)

    from gyracore_primer.engine import design
    sites, _titles, err = design.run_blast_sites(
        {"P1": "ACGTACGTACGTACGTACGT"}, db, design.parse_args([]))
    assert not err, f"blastn did not run: {err}"
    assert sites, "the search found nothing although the sequence is in the database"
