# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""Cloning: the ORF, the reading frame, the protective bases, the restriction sites.

The reading frame is the costliest place here to get wrong: a bad result only
shows after the primers have been synthesized, the cloning done and the
construct sequenced.
"""

import random

import pytest

from gyracore_primer.assays import cloning


@pytest.fixture
def orf():
    """An ORF without an internal stop codon: ATG + 200 codons + TAA."""
    r = random.Random(3)
    stops = {"TAA", "TAG", "TGA"}
    body = []
    while len(body) < 200:
        c = "".join(r.choice("ACGT") for _ in range(3))
        if c not in stops:
            body.append(c)
    return "ATG" + "".join(body) + "TAA"


# ── odczyt ORF ──────────────────────────────────────────────────────────────
def test_the_orf_is_found_and_in_frame(orf, lab):
    out = cloning.for_sequence(orf, lab)
    o = out["orf"]
    assert o["start"] == 0
    assert (o["end"] - o["start"]) % 3 == 0
    assert o["stop"] == "TAA"
    assert o["aa"] == 201            # 200 codons + ATG, the stop does not count


def test_too_short_a_sequence_gives_a_readable_error(lab):
    with pytest.raises(ValueError, match="60"):
        cloning.for_sequence("ATG" + "ACG" * 5, lab)


def test_an_orf_from_the_annotation_checks_the_frame():
    """A CDS out of frame has to be reported, not accepted silently."""
    seq = "ATG" + "ACG" * 50 + "TAA"
    start, end, notes = cloning.orf_from_cds(seq, 1, len(seq))     # shifted by 1
    assert notes, "CDS poza ramką przeszedł bez uwagi"


# ── startery do klonowania ──────────────────────────────────────────────────
def test_a_primer_is_made_of_described_parts(orf, lab):
    """Every primer is: protective bases + the enzyme site + the filler + the annealing part."""
    out = cloning.for_sequence(orf, lab, enz_f="NdeI", enz_r="XhoI")
    for side in ("F", "R"):
        p = out[side]
        assert p["seq"] == p["guard"] + p["site"] + p["fill"] + p["extra"] + p["anneal"]
        assert len(p["anneal"]) >= 18         # the annealing part 18-21 bp [47]


def test_protective_bases_before_the_restriction_site(orf, lab):
    """3-6 bases before the site, so that the enzyme cuts at all [47, 48]."""
    out = cloning.for_sequence(orf, lab, enz_f="NdeI", enz_r="XhoI", guard_n=6)
    for side in ("F", "R"):
        assert 3 <= len(out[side]["guard"]) <= 8


def test_the_temperature_is_computed_from_the_annealing_part(orf, lab):
    """The annealing depends on the annealing part, not on the whole primer [47]."""
    out = cloning.for_sequence(orf, lab, enz_f="NdeI", enz_r="XhoI")
    for side in ("F", "R"):
        p = out[side]
        assert p["tm_anneal"] != p["tm_full"]
        assert 50.0 <= p["tm_anneal"] <= 72.0


def test_an_enzyme_cutting_inside_the_insert_is_reported(lab):
    """An enzyme that cuts inside the insert would destroy the construct."""
    r = random.Random(9)
    stops = {"TAA", "TAG", "TGA"}
    body = []
    while len(body) < 60:
        c = "".join(r.choice("ACGT") for _ in range(3))
        if c not in stops:
            body.append(c)
    # CATATG = the NdeI site, put in frame into the middle of the ORF
    seq = "ATG" + "".join(body[:30]) + "CATATG" + "".join(body[30:]) + "TAA"
    out = cloning.for_sequence(seq, lab, enz_f="NdeI", enz_r="XhoI")
    assert out["internal_sites"], "enzym tnący wewnątrz insertu nie został zgłoszony"


def test_the_stop_codon_can_be_kept_or_removed(orf, lab):
    with_stop = cloning.for_sequence(orf, lab, keep_stop=True)
    without = cloning.for_sequence(orf, lab, keep_stop=False)
    assert with_stop["keep_stop"] is True and without["keep_stop"] is False
    assert with_stop["product_len"] != without["product_len"]


def test_the_product_contains_the_whole_orf(orf, lab):
    out = cloning.for_sequence(orf, lab)
    o = out["orf"]
    assert orf[o["start"]:o["end"]] in out["product"]


# ── enzymy ──────────────────────────────────────────────────────────────────
def test_an_unknown_enzyme_does_not_crash_the_program():
    assert cloning.enzyme_info("NieMaTakiegoEnzymu") is None


@pytest.mark.parametrize("name,site", [("EcoRI", "GAATTC"), ("NdeI", "CATATG"),
                                       ("XhoI", "CTCGAG"), ("BamHI", "GGATCC")])
def test_enzyme_sites_come_from_rebase(name, site):
    """The sites come from REBASE through Bio.Restriction [50] — not from the program code."""
    info = cloning.enzyme_info(name)
    assert info is not None and info["site"] == site


def test_searching_for_sites_in_a_sequence():
    """What is returned are the cut positions after Bio.Restriction (1-based
    numbering, the position of the base after the cut), not the starts of the
    match. EcoRI cuts G^AATTC, so for a site starting at index 4 (0-based) the cut
    falls on 6."""
    seq = "TTTT" + "GAATTC" + "AAAA" + "GAATTC" + "TTTT"
    assert cloning.enzyme_sites("EcoRI", seq) == [6, 16]
    assert cloning.enzyme_sites("EcoRI", "ACGT" * 10) == []


def test_the_design_is_reproducible(orf, lab):
    a = cloning.for_sequence(orf, lab, enz_f="NdeI", enz_r="XhoI")
    b = cloning.for_sequence(orf, lab, enz_f="NdeI", enz_r="XhoI")
    assert a["F"]["seq"] == b["F"]["seq"] and a["R"]["seq"] == b["R"]["seq"]
