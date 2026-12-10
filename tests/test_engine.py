# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""The engine: the profiles, the GC-range fallback steps, the melting model, the amplicon rules.

These values came out of the benchmark on the PrimerBank pairs
(docs/BENCHMARK.md). If anyone changes them without repeating the benchmark, the
tests are to say so.
"""

import pytest

from gyracore_primer.engine import design as eng
from gyracore_primer.engine import melt


# ── profile ─────────────────────────────────────────────────────────────────
def test_the_strict_profile_after_the_methodology_change():
    """After the benchmark (2.0.0) the 3′ end rule is <= 3 Watson-Crick pairs.

    Before it was <= 2 pairs with wobble G·T pairs counted — that rule took the
    "recommended" mark away from 89 % of the pairs that did work in the
    experiment.
    """
    p = eng.PROFILES["restrykcyjny"]
    assert p["max_3prime_pairs"] == 3
    assert p["count_wobble"] is False


def test_structure_thresholds_in_the_strict_profile():
    p = eng.PROFILES["restrykcyjny"]
    assert p["max_hairpin_tm"] == 40.0
    assert p["max_dimer_tm"] == 40.0
    assert p["max_end_dimer_tm"] == 30.0
    assert p["eval_at_lab"] is True          # struktury liczone w warunkach reakcji


def test_there_are_two_profiles():
    assert set(eng.PROFILES) == {"restrykcyjny", "standard"}


# ── zakres GC i krok awaryjny ───────────────────────────────────────────────
def test_gc_ranges():
    """The fallback step stays within the Primer3 default range (20-80 %)."""
    assert eng.GC_RANGE == (40.0, 60.0)
    assert eng.GC_WIDE == (30.0, 70.0)
    assert 20.0 <= eng.GC_WIDE[0] < eng.GC_RANGE[0]
    assert eng.GC_RANGE[1] < eng.GC_WIDE[1] <= 80.0


def test_the_fallback_step_is_added_at_the_end_of_the_group():
    steps = [("A, x", {"n": 1}), ("A, y", {"n": 2}), ("B", {"n": 3})]
    out = eng._gc_steps(steps)
    labels = [s[0] for s in out]
    # after the last step of each group ("A", "B") comes a step with a wider GC
    assert labels == ["A, x", "A, y", f"A, y, {eng.GC_STEP}", "B", f"B, {eng.GC_STEP}"]
    wide = out[2][-1]
    assert wide["gc_min"] == eng.GC_WIDE[0] and wide["gc_max"] == eng.GC_WIDE[1]
    assert wide["n"] == 2                     # the rest of the step settings stay


def test_the_fallback_step_leaves_a_note_in_the_result():
    """The user has to know that the pair was found with a relaxed GC range."""
    assert eng._gc_note("zwykły krok") == []
    note = eng._gc_note(f"krok, {eng.GC_STEP}")
    assert note and "30" in note[0] and "70" in note[0]


# ── the amplicon rules and the kind of readout ──────────────────────────────
def test_the_short_amplicon_threshold():
    assert eng.SHORT_AMPLICON == 100


def test_the_kinds_of_readout():
    """dPCR and a gel have no melting curve — the description has to say so plainly."""
    d = eng._DETECTION_PL
    assert set(d) == {"qpcr", "gel", "dpcr"}
    assert "bez krzywej topnienia" in d["gel"]
    assert "bez krzywej topnienia" in d["dpcr"]


# ── repeats in the sequence ─────────────────────────────────────────────────
@pytest.mark.parametrize("seq,mono,di", [
    ("AAAACGCGCGTT", 4, 3),       # AAAA + (CG)x3
    ("ACGTACGTACGT", 1, 1),       # a four-base repeat is not a dinucleotide
    ("GGGGGGGG", 8, 1),           # a single-base run does not count as a dinucleotide
    ("ATATATATAT", 1, 5),
])
def test_counting_repeats(seq, mono, di):
    """The longest run of one base and the dinucleotide repeats separately —
    PRIMER_MAX_POLY_X concerns the first one."""
    assert eng.max_repeat_units(seq) == (mono, di)


# ── model topnienia ─────────────────────────────────────────────────────────
def test_a_gc_rich_product_melts_higher():
    """The basic property of the model: more G=C pairs, a higher Tm."""
    at = melt.summary("AT" * 60, 50.0, 3.0, 0.8)
    gc = melt.summary("GC" * 60, 50.0, 3.0, 0.8)
    assert gc["tm"] > at["tm"] + 10


def test_a_higher_salt_concentration_raises_tm():
    seq = "ACGTTGCACGATCGATCGGCTTAACCGGATCGATCGTAGC" * 3
    low = melt.summary(seq, 20.0, 0.0, 0.0)["tm"]
    high = melt.summary(seq, 200.0, 0.0, 0.0)["tm"]
    assert high > low


def test_two_domains_give_two_peaks():
    """An amplicon with clearly different GC stretches has more than one melting
    peak — that is what the warning about a melting curve with two peaks rests on
    [18, 45]."""
    import random

    def domain(n, gc, seed):
        r = random.Random(seed)
        return "".join(r.choice("GC") if r.random() < gc else r.choice("AT")
                       for _ in range(n))

    # dwa realne odcinki: GC 30 % i GC 70 %, jak w amplikonie na granicy wyspy CpG
    out = melt.summary(domain(120, 0.30, 1) + domain(120, 0.70, 2), 50.0, 3.0, 0.8)
    assert out["n_peaks"] >= 2, f"spodziewane ≥ 2 piki, jest {out['n_peaks']}"
    assert out["second_peak"] is not None


def test_a_uniform_amplicon_has_one_peak():
    out = melt.summary("ACGTTGCAACGTTGCAACGTTGCAACGTTGCA" * 5, 50.0, 3.0, 0.8)
    assert out["n_peaks"] == 1
    assert out["second_peak"] is None


def test_the_summary_states_the_model():
    """The report has to show which model the curve was computed with."""
    out = melt.summary("ACGT" * 40, 50.0, 3.0, 0.8)
    assert "Poland" in out["model"] and "SantaLucia" in out["model"]
    assert out["na_eq_mM"] > 0


def test_the_salt_is_converted_to_a_sodium_equivalent():
    """Mg²⁺ raises the sodium equivalent — without it the Tm in the master mix would be too low."""
    without_mg = melt.na_equivalent(50.0, 0.0, 0.0)
    with_mg = melt.na_equivalent(50.0, 3.0, 0.8)
    assert with_mg > without_mg


# ── warstwa sieciowa (Ensembl) ──────────────────────────────────────────────
def test_retry_after_accepts_seconds_and_a_date():
    """HTTP allows `Retry-After` to carry a number of seconds **or** a date.

    A SNP request must not fall over with a `ValueError` when the server sends a
    date, and the waiting has to have an upper bound — otherwise the program would
    stand still with a stopped progress bar.
    """
    import datetime
    import email.utils

    from gyracore_primer.engine.assay import _retry_after

    assert _retry_after("5", 2.0) == 5.0
    assert _retry_after("", 2.0) == 2.0
    assert _retry_after(None, 2.0) == 2.0
    assert _retry_after("coś nie tak", 2.0) == 2.0
    assert _retry_after("99999", 2.0) == 60.0            # the upper bound of the waiting
    assert _retry_after("Wed, 21 Oct 2015 07:28:00 GMT", 2.0) == 2.0   # a date in the past
    future = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=9)
    assert 5.0 <= _retry_after(email.utils.format_datetime(future), 2.0) <= 10.0
