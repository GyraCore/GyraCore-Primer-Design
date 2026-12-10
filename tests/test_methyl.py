# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""Methylation: bisulfite conversion, CpG islands, the MSP / BSP / MS-HRM rules."""

import pytest

from gyracore_primer.assays import methyl


# ── konwersja bisulfitowa ───────────────────────────────────────────────────
def test_unmethylated_converts_every_c():
    """Without methylation bisulfite converts every cytosine, in CpG as well."""
    assert methyl.convert("ACGTACGCGT", methylated=False) == "ATGTATGTGT"
    assert "C" not in methyl.convert("CCCCCCCC", methylated=False)


def test_methylated_leaves_the_c_in_cpg():
    """With methylation the cytosine in CpG stays — that is what MSP rests on [57]."""
    assert methyl.convert("ACGTACGCGT", methylated=True) == "ACGTACGCGT"
    assert methyl.convert("ACATACA", methylated=True) == "ATATATA"   # C poza CpG mimo to znika


def test_the_bottom_strand_is_the_reverse_complement_after_conversion():
    seq = "ACGTACGCGT"
    assert methyl.convert(seq, False, "bottom") == \
        methyl.convert(methyl.revcomp(seq), False, "top")


def test_the_conversion_does_not_change_the_length():
    seq = "ACGTTGCACGATCGATCGGCTA" * 10
    for meth in (False, True):
        for strand in ("top", "bottom"):
            assert len(methyl.convert(seq, meth, strand)) == len(seq)


def test_an_empty_sequence():
    assert methyl.convert("") == ""


# ── wyspy CpG ───────────────────────────────────────────────────────────────
def test_an_island_is_found_only_where_there_is_one(cpg_seq):
    isl = methyl.cpg_islands(cpg_seq)
    assert isl, "nie znalazłam wyspy w sekwencji, która ją ma"
    for i in isl:
        assert i["end"] - i["start"] >= 200          # Gardiner-Garden [61]
        assert i["gc"] > 50.0
        assert i["oe"] > 0.6
    # the island lies in the middle, not on the poor edges
    assert any(350 < i["start"] < 800 for i in isl)


def test_at_rich_dna_has_no_island():
    assert methyl.cpg_islands("ATATATATAT" * 100) == []


def test_the_gardiner_garden_thresholds_are_the_default():
    """The island criteria are to be those of the source work [61], not picked by eye."""
    import inspect
    d = inspect.signature(methyl.cpg_islands).parameters
    assert d["win"].default == 200
    assert d["gc_min"].default == 50.0
    assert d["oe_min"].default == 0.6


# ── projektowanie ───────────────────────────────────────────────────────────
def test_too_short_a_sequence_gives_a_readable_error(lab):
    with pytest.raises(ValueError, match="120"):
        methyl.design("ACGT" * 5, lab)


def _assay(seq, lab, kind, **kw):
    out = methyl.design(seq, lab, kinds=[kind], **kw)
    assert kind in out["assays"], out["errors"].get(kind, "brak wyniku")
    return out["assays"][kind]


def test_the_msp_m_and_u_pairs_lie_in_the_same_stretch(cpg_seq, lab):
    """The pair for methylated and for unmethylated DNA has to probe the same place.

    Before this was fixed, the M and U pairs could fall in different parts of the
    island, and then they measured two different places.
    """
    pairs = _assay(cpg_seq, lab, "msp")["pairs"]
    m, u = pairs["M"], pairs["U"]
    assert abs(m["F"]["start"] - u["F"]["start"]) <= 60
    assert abs(m["R"]["end"] - u["R"]["end"]) <= 60


def test_the_msp_primers_end_on_a_cpg(cpg_seq, lab):
    """A 3′ end on a CpG tells a methylated template from an unmethylated one [57, 59]."""
    pairs = _assay(cpg_seq, lab, "msp")["pairs"]
    for key in ("M", "U"):
        for side in ("F", "R"):
            assert pairs[key][side]["cpg_end"], f"MSP {key}/{side} nie kończy się na CpG"


def test_the_msp_m_and_u_primers_differ_in_sequence(cpg_seq, lab):
    pairs = _assay(cpg_seq, lab, "msp")["pairs"]
    assert pairs["M"]["F"]["seq"] != pairs["U"]["F"]["seq"]
    assert pairs["M"]["R"]["seq"] != pairs["U"]["R"]["seq"]


def test_the_bsp_primers_avoid_cpg(cpg_seq, lab):
    """A BSP primer is to bind regardless of methylation — no CpG in the binding site [58]."""
    bsp = _assay(cpg_seq, lab, "bsp")
    for side in ("F", "R"):
        assert "CG" not in bsp[side]["seq"], f"BSP {side} ma CpG w miejscu wiązania"


def test_bsp_has_converted_cytosines_in_the_primer(cpg_seq, lab):
    """A converted C in the primer is the control of a complete bisulfite conversion [58, 59]."""
    bsp = _assay(cpg_seq, lab, "bsp")
    for side in ("F", "R"):
        assert bsp[side]["conv_c"] >= methyl.MIN_CONV_C


def test_an_amplicon_without_cpg_gets_a_warning(cpg_seq, lab):
    """If the amplicon does not cover a CpG, reading the methylation makes no
    sense — the program has to say so, and not give a design without a word."""
    bsp = _assay(cpg_seq, lab, "bsp")
    if bsp["cpg"] < methyl.MIN_CPG_AMP:
        assert any("CpG" in n for n in bsp["notes"]), \
            "amplikon prawie bez CpG, a w uwagach nic o tym nie ma"


def test_pointing_at_a_region_hits_the_island(cpg_seq, lab):
    """With the region of the island given, the amplicon is to cover its CpG."""
    isl = methyl.cpg_islands(cpg_seq)[0]
    bsp = _assay(cpg_seq, lab, "bsp", region=(isl["start"], isl["end"]))
    assert bsp["cpg"] >= methyl.MIN_CPG_AMP


def test_the_amplicon_lengths_stay_within_the_ranges(cpg_seq, lab):
    isl = methyl.cpg_islands(cpg_seq)[0]
    reg = (isl["start"], isl["end"])
    bsp = _assay(cpg_seq, lab, "bsp", region=reg)
    msp = _assay(cpg_seq, lab, "msp", region=reg)
    assert methyl.BSP_AMP[0] <= bsp["product"] <= methyl.BSP_AMP[1]
    assert methyl.MSP_AMP[0] <= msp["pairs"]["M"]["product"] <= methyl.MSP_AMP[1]
    assert methyl.MSP_AMP[0] <= msp["pairs"]["U"]["product"] <= methyl.MSP_AMP[1]


def test_a_failed_assay_goes_to_errors_and_not_to_an_exception(cpg_seq, lab):
    """When one assay cannot be designed, the others are to come out, and the
    reason is to be given — the program must not simply fall over."""
    out = methyl.design(cpg_seq, lab, kinds=["bsp", "msp", "mshrm"])
    assert out["assays"], "nie wyszedł żaden test"
    for kind, why in (out["errors"] or {}).items():
        assert isinstance(why, str) and why, f"{kind}: pusty powód niepowodzenia"
        assert kind not in out["assays"]


def test_the_design_is_reproducible_down_to_the_sequence(cpg_seq, lab):
    """The same input material has to give the same result — otherwise a design
    described in a publication cannot be reproduced."""
    a = _assay(cpg_seq, lab, "bsp")
    b = _assay(cpg_seq, lab, "bsp")
    assert a["F"]["seq"] == b["F"]["seq"]
    assert a["R"]["seq"] == b["R"]["seq"]
