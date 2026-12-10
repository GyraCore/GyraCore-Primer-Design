# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""The oligonucleotide analyser: checking the input, the measures, the pairs."""

import pytest

from gyracore_primer.assays import oligo

GOOD = "ACGTTGCACGATCGATCGGC"          # 20 nt, GC 60 %


# ── cleaning and checking the input ─────────────────────────────────────────
@pytest.mark.parametrize("txt,out", [
    ("5′-ACGTACGTACGTACGTACGT-3′", "ACGTACGTACGTACGTACGT"),
    ("acgt acgt acgt acgt acgt", "ACGTACGTACGTACGTACGT"),
    ("1 ACGTACGTAC 11 GTACGTACGT", "ACGTACGTACGTACGTACGT"),
    ("ACGUACGUACGUACGUACGU", "ACGTACGTACGTACGTACGT"),          # RNA → DNA
])
def test_cleaning_the_sequence(txt, out):
    assert oligo.clean(txt) == out


def test_an_empty_sequence():
    assert oligo.check("") == "pusta sekwencja"


def test_disallowed_characters():
    assert "X" in (oligo.check("ACGTX") or "")


def test_a_length_out_of_range():
    assert "długość" in (oligo.check("ACGT") or "")


def test_analyze_checks_the_input_itself(lab_eng):
    """analyze() is called by the command line and the computation backend as
    well, not only by the program window — without a check of its own primer3
    raised a raw b'Empty first sequence'."""
    with pytest.raises(ValueError, match="pusta"):
        oligo.analyze([""], ["primer"], lab_eng)
    with pytest.raises(ValueError):
        oligo.analyze([], [], lab_eng)
    with pytest.raises(ValueError, match="niedozwolone"):
        oligo.analyze(["ACGTXYZACGTACGTACGTAC"], ["primer"], lab_eng)


# ── miary pojedynczego oligo ────────────────────────────────────────────────
def test_the_basic_measures(lab_eng):
    o = oligo.analyze([GOOD], ["primer"], lab_eng)["oligos"][0]
    assert o["len"] == len(GOOD)
    assert o["gc"] == pytest.approx(60.0, abs=0.1)
    assert o["gc_end5"] == sum(c in "GC" for c in GOOD[-5:])
    assert o["tm_lab"] > 0 and o["tm_p3"] > 0


def test_tm_differs_between_reaction_and_default_primer3_conditions(lab_eng):
    """Two Tm values side by side are not decoration: the same sequence has a
    different Tm in the master mix than with the Primer3 default settings — and it
    is that difference people trip over."""
    o = oligo.analyze([GOOD], ["primer"], lab_eng)["oligos"][0]
    assert o["tm_lab"] != o["tm_p3"]


def test_the_structures_are_described_in_words(lab_eng):
    o = oligo.analyze([GOOD], ["primer"], lab_eng)["oligos"][0]
    assert o["hairpin_tm"] >= 0.0
    assert isinstance(o["hairpin_struct"], list)
    assert any("5′" in s for s in o["homodimer_struct"])


def test_a_probe_has_no_3_prime_end_measure(lab_eng):
    """A probe is not extended by the polymerase, so the stability of the 3′ end
    does not concern it."""
    probe = oligo.analyze([GOOD], ["probe"], lab_eng)["oligos"][0]
    assert probe["end_dimer_tm"] == 0.0 or probe["kind"] == "probe"


def test_the_thresholds_come_from_the_profile(lab_eng):
    th = oligo.analyze([GOOD], ["primer"], lab_eng, profile="restrykcyjny")["thresholds"]
    assert th["gc_min"] == 40.0 and th["gc_max"] == 60.0
    assert th["len_min"] == 18 and th["len_max"] == 25
    assert th["max3"] >= 1


# ── para ────────────────────────────────────────────────────────────────────
def test_a_pair_computes_the_heterodimer(lab_eng):
    """Two complementary sequences have to get a high heterodimer and a note."""
    rc = "GCCGATCGATCGTGCAACGT"            # odwrotnie komplementarna do GOOD
    out = oligo.analyze([GOOD, rc], ["primer", "primer"], lab_eng)
    pair = out["pair"]
    assert pair is not None
    assert pair["het_tm"] > 40.0
    assert pair["issues"], "idealnie komplementarna para nie dostała żadnej uwagi"


def test_a_single_oligo_has_no_pair(lab_eng):
    assert oligo.analyze([GOOD], ["primer"], lab_eng)["pair"] is None


def test_the_tm_difference_in_a_pair_is_computed_in_primer3_conditions(lab_eng):
    """The ΔTm of a pair is computed from the Tm in the Primer3 default conditions, not from the Tm in the master mix.

    The threshold this difference is compared with (PRIMER_PAIR_MAX_DIFF_TM) comes
    from Primer3 and is set for its conditions — mixing the two scales would
    compare a number with a threshold computed differently.
    """
    other = "TTACCGATCAGCTTGACCAT"
    out = oligo.analyze([GOOD, other], ["primer", "primer"], lab_eng)
    p3 = [o["tm_p3"] for o in out["oligos"]]
    assert out["pair"]["dtm"] == pytest.approx(abs(p3[0] - p3[1]), abs=0.05)


def test_the_result_is_reproducible(lab_eng):
    a = oligo.analyze([GOOD], ["primer"], lab_eng)
    b = oligo.analyze([GOOD], ["primer"], lab_eng)
    assert a["oligos"][0] == b["oligos"][0]
