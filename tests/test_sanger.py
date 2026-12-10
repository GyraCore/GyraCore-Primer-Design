# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""Sanger sequencing: the coverage by reads, the uniqueness of the primers.

The coverage is what matters most: a gap in the plan means a stretch of the
construct that nobody will read — and that only comes out after the reactions have
been paid for.
"""

import pytest

from gyracore_primer.assays import sanger


@pytest.fixture
def plan(plain_seq, lab):
    return sanger.plan(plain_seq, lab)


def test_too_short_a_sequence_gives_a_readable_error(lab):
    with pytest.raises(ValueError, match="100"):
        sanger.plan("ACGT" * 5, lab)


def test_the_plan_covers_everything_without_gaps(plan, plain_seq):
    assert plan["length"] == len(plain_seq)
    assert plan["gaps"] == []
    assert plan["covered"] == len(plain_seq)


def test_both_strands_are_covered_when_that_was_asked_for(plan, plain_seq):
    assert plan["both_strands"] is True
    assert plan["covered_both"] == len(plain_seq)


def test_one_strand_needs_fewer_reactions(plain_seq, lab):
    one = sanger.plan(plain_seq, lab, both_strands=False)
    two = sanger.plan(plain_seq, lab, both_strands=True)
    assert one["n_reactions"] <= two["n_reactions"]
    assert one["gaps"] == []


def test_the_vector_primers_have_no_sequence(plan):
    """The reads from the vector are done with the supplier's ready primers — the
    program does not design them, it only counts them in the coverage [51]."""
    vec = [p for p in plan["primers"] if p["vector"]]
    assert vec, "plan nie korzysta z odczytów z wektora"
    for p in vec:
        assert p["seq"] == ""
        assert p["covers"][1] > p["covers"][0]


def test_the_custom_primers_have_correct_parameters(plan):
    own = [p for p in plan["primers"] if not p["vector"]]
    assert own, "plan nie zawiera własnych starterów"
    for p in own:
        assert sanger.LEN[0] <= len(p["seq"]) <= sanger.LEN[1]
        assert sanger.TM_RANGE[0] <= p["tm"] <= sanger.TM_RANGE[1]
        assert sanger.GC_RANGE[0] <= p["gc"] <= sanger.GC_RANGE[1]


def test_a_primer_matches_only_once_in_the_construct(plan, plain_seq):
    """A primer that binds in two places gives an unreadable read [51]."""
    for p in plan["primers"]:
        if p["vector"] or not p["seq"]:
            continue
        assert sanger.occurrences(p["seq"], plain_seq) == 1, \
            f"starter {p['seq']} pasuje w kilku miejscach"


def test_the_reads_overlap(plan):
    """Neighbouring reads of the same strand have to overlap — otherwise there is
    no reliable read where they meet."""
    for strand in ("+", "-"):
        spans = sorted((p["covers"] for p in plan["primers"] if p["strand"] == strand),
                       key=lambda c: c[0])
        for a, b in zip(spans, spans[1:]):
            assert b[0] <= a[1], f"luka między odczytami na nici {strand}: {a} i {b}"


def test_a_shorter_read_needs_more_reactions(plain_seq, lab):
    short = sanger.plan(plain_seq, lab, read_usable=400)
    long = sanger.plan(plain_seq, lab, read_usable=900)
    assert short["n_reactions"] >= long["n_reactions"]
    assert short["gaps"] == [] and long["gaps"] == []


def test_a_given_region_narrows_the_plan(plain_seq, lab):
    whole = sanger.plan(plain_seq, lab)
    part = sanger.plan(plain_seq, lab, region=(400, 900))
    assert part["n_reactions"] <= whole["n_reactions"]
    assert part["region"] == [400, 900] or tuple(part["region"]) == (400, 900)


def test_a_very_long_sequence_does_not_hang_the_program(lab):
    """The MAX_PRIMERS safeguard: the plan is to come to an end, not grow for ever."""
    import random
    r = random.Random(1)
    seq = "".join(r.choice("ACGT") for _ in range(60000))
    p = sanger.plan(seq, lab)
    assert p["n_primers"] <= sanger.MAX_PRIMERS


def test_the_plan_is_reproducible(plain_seq, lab):
    a = sanger.plan(plain_seq, lab)
    b = sanger.plan(plain_seq, lab)
    assert [x["seq"] for x in a["primers"]] == [x["seq"] for x in b["primers"]]
