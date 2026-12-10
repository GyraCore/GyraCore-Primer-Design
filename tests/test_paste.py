# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""Pasting: custom sequences, DNA regions and the SNP marking.

These are the formats the user pastes by hand, so a silent mistake is easiest
here: the program accepts the text but understands it differently from the way
the person wrote it.
"""

import pytest

from gyracore_primer.assays import dna, snp
from gyracore_primer.engine import design as eng


# ── custom sequences ────────────────────────────────────────────────────────
def test_a_bare_sequence_without_a_header():
    out = eng.parse_fasta_text("ACGT" * 50)
    assert len(out) == 1
    assert out[0]["seq"] == "ACGT" * 50
    assert out[0]["auto"] is True            # the name given by the program


def test_a_fasta_header_gives_the_name():
    out = eng.parse_fasta_text(">mojgen opis\n" + "ACGT" * 50)
    assert out[0]["id"] == "mojgen"
    assert out[0]["auto"] is False


def test_an_empty_line_separates_the_sequences():
    out = eng.parse_fasta_text("ACGT" * 50 + "\n\n" + "TTGC" * 50)
    assert [o["seq"] for o in out] == ["ACGT" * 50, "TTGC" * 50]


def test_genbank_numbers_and_spaces_are_removed():
    txt = "   1 acgtacgtac gtacgtacgt\n  21 acgtacgtac gtacgtacgt\n"
    out = eng.parse_fasta_text(txt)
    assert out[0]["seq"] == "ACGTACGTACGTACGTACGT" * 2


def test_u_is_replaced_with_t():
    assert "U" not in eng.parse_fasta_text("AUGC" * 50)[0]["seq"]


def test_rubbish_gives_no_sequence():
    assert eng.parse_fasta_text("to nie jest sekwencja!!! 12345") == []
    assert eng.parse_fasta_text("") == []


def test_lowercase_means_an_intron():
    """Lowercase in the middle = an intron; the exon boundaries go to case_junctions."""
    out = eng.parse_fasta_text("ACGT" * 25 + "acgt" * 25 + "ACGT" * 25)
    assert out[0]["case_junctions"], "granica egzon–intron nie została wykryta"


def test_a_short_lowercase_run_is_not_an_intron():
    """Below MIN_INTRON_CASE lowercase is usually only a matter of style."""
    short = "ACGT" * 25 + "acg" + "ACGT" * 25
    assert not eng.parse_fasta_text(short)[0]["case_junctions"]


# ── regiony DNA ─────────────────────────────────────────────────────────────
@pytest.mark.parametrize("txt,chrom", [
    ("chr1:1000-2000", "chr1"),              # UCSC
    ("1:1000-2000", "1"),                    # Ensembl (bez „chr”)
    ("chr1\t1000\t2000", "chr1"),            # BED / wklejone z arkusza
    ("chr1 1000 2000", "chr1"),
    ("chr1:1,000-2,000", "chr1"),            # with a thousands separator
])
def test_the_coordinate_formats(txt, chrom):
    q = dna.dna_queries(txt)
    assert len(q) == 1
    assert q[0][2]["locus"] == [chrom, 1000, 2000]


def test_a_wrong_range_is_rejected():
    with pytest.raises(ValueError):
        dna.dna_queries("chr1:500-100")


def test_an_unrecognized_line_is_rejected():
    with pytest.raises(ValueError):
        dna.dna_queries("chrZ:abc-xyz")


def test_empty_text_means_no_queries():
    assert dna.dna_queries("") == []


# ── zaznaczenie SNP ─────────────────────────────────────────────────────────
def test_the_bracket_marker():
    seq, pos, alleles, _ = snp.parse_marked("ACGT" * 20 + "[A/G]" + "ACGT" * 20)
    assert alleles == ("A", "G")
    assert seq[pos] == "A"
    assert len(seq) == 161


def test_the_iupac_code():
    seq, pos, alleles, _ = snp.parse_marked("ACGT" * 20 + "R" + "ACGT" * 20)
    assert alleles == ("A", "G")
    assert seq[pos] == "A"


def test_a_wrong_marker_does_not_pass_silently():
    """“[X/Y]” must not be taken for a C/T SNP (Y is the IUPAC code for C/T).

    Before 2.8.3 the bracket was removed like any other character, and the letter
    Y from inside it taken for a SNP somewhere else — the program designed an
    assay for C/T.
    """
    with pytest.raises(ValueError, match=r"zaznaczeni"):
        snp.parse_marked("ACGT" * 20 + "[X/Y]" + "ACGT" * 20)


def test_an_incomplete_marker_does_not_pass():
    with pytest.raises(ValueError):
        snp.parse_marked("ACGT" * 20 + "[A/]" + "ACGT" * 20)


def test_several_variable_sites_are_an_error():
    with pytest.raises(ValueError, match="kilka"):
        snp.parse_marked("ACGT" * 10 + "R" + "ACGT" * 10 + "Y" + "ACGT" * 10)


def test_no_marking_is_an_error():
    with pytest.raises(ValueError):
        snp.parse_marked("ACGT" * 40)
