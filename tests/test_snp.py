# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""SNP genotyping: telling the alleles apart, ARMS / tetra-ARMS / HRM."""

import pytest

from gyracore_primer.assays import snp


# ── telling the alleles apart ───────────────────────────────────────────────
def test_the_3_prime_end_stability_sees_the_mismatch(lab):
    """A mismatch at the 3′ end has to lower the score.

    That is the heart of ARMS. calc_heterodimer did not see it (it gave 62.9
    against 62.1 °C, that is a difference of 0.8 °C) — which is why the program
    computes the stability of the 3′ end (calc_end_stability), which for the same
    case gave 62.9 against 53.2 °C. If anyone went back to the old measure, this
    test will fail.
    """
    tmpl = "GCTAGCTTACCGATCAGCTTGACCATGGCTAAGCTTGCAA"
    good = "TTACCGATCAGCTTGACCATGG"[:20]            # pasuje do matrycy
    bad = good[:-1] + ("A" if good[-1] != "A" else "C")   # zmieniony koniec 3′
    tm_good = snp.end_stability(good, tmpl, lab)
    tm_bad = snp.end_stability(bad, tmpl, lab)
    assert tm_good - tm_bad >= 3.0, (
        f"niedopasowany koniec 3′ obniża wynik tylko o {tm_good - tm_bad:.1f} °C")


def test_the_stability_is_never_negative(lab):
    """Negative values gave nonsensical Tm differences (e.g. 85 °C) — they are clamped."""
    tmpl = "ATATATATATATATATATATATATATATATAT"
    assert snp.end_stability("GGGGGCCCCCGGGGGCCCCC", tmpl, lab) >= 0.0


@pytest.mark.parametrize("alleles,expected", [
    (("A", "G"), 1), (("C", "T"), 1),      # a swap between the pairs A::T and G::C
    (("A", "C"), 2), (("G", "T"), 2),
    (("C", "G"), 3),                       # para zachowana — trudne dla HRM
    (("A", "T"), 4),
])
def test_the_snp_class_after_liew(alleles, expected):
    """Classes 1-4 after Liew et al. 2004 [55]; classes 3 and 4 are hard for HRM."""
    assert snp.snp_class(alleles) == expected


# ── projektowanie ───────────────────────────────────────────────────────────
@pytest.fixture
def ctx(plain_seq, lab):
    return snp.design(plain_seq, 600, ("A", "G"), lab)


def test_a_position_outside_the_sequence_is_an_error(plain_seq, lab):
    with pytest.raises(ValueError, match="poza"):
        snp.design(plain_seq, 99999, ("A", "G"), lab)


def test_the_context_shows_the_alleles(ctx):
    assert "[A/G]" in ctx["context"]


def test_the_allele_specific_primers_end_on_the_snp(ctx, plain_seq):
    """The 3′ end of an ARMS primer has to lie on the SNP [52]."""
    arms = ctx["assays"].get("arms")
    assert arms is not None, "fikstura jest stała, więc brak ARMS to regresja"
    for allele, p in arms["primers"].items():
        assert p["seq"][-1] in (allele, snp.revcomp(allele)), \
            f"starter dla allelu {allele} nie kończy się na tym allelu"


def test_arms_tells_the_alleles_apart(ctx):
    """The difference in 3′ end stability between the matching template and the other one."""
    arms = ctx["assays"].get("arms")
    assert arms is not None, "fikstura jest stała, więc brak ARMS to regresja"
    for allele, p in arms["primers"].items():
        assert p["dtm"] > 0, f"starter {allele} nie odróżnia alleli (ΔTm = {p['dtm']})"
        assert p["end_match"] >= p["end_other"]


def test_the_arms_primers_differ_only_at_the_end(ctx):
    arms = ctx["assays"].get("arms")
    assert arms is not None, "fikstura jest stała, więc brak ARMS to regresja"
    a, g = (arms["primers"][k]["seq"] for k in sorted(arms["primers"]))
    assert len(a) == len(g)
    assert sum(x != y for x, y in zip(a, g)) <= 2    # allel + ewentualne drugie niedopasowanie


def test_the_hrm_amplicon_is_short_and_contains_the_snp(ctx):
    """HRM is done on short amplicons [55], and the SNP has to lie inside."""
    hrm = ctx["assays"].get("hrm")
    assert hrm is not None, "fikstura jest stała, więc brak HRM to regresja"
    assert snp.HRM_AMP[0] <= hrm["product"] <= snp.HRM_AMP[1]
    assert 0 < hrm["snp_offset"] < hrm["product"]


def test_hrm_gives_the_tm_of_both_alleles(ctx):
    hrm = ctx["assays"].get("hrm")
    assert hrm is not None, "fikstura jest stała, więc brak HRM to regresja"
    assert set(hrm["tm"]) == {"A", "G"}
    assert hrm["dtm"] == pytest.approx(abs(hrm["tm"]["A"] - hrm["tm"]["G"]), abs=0.05)


def test_classes_3_and_4_get_a_warning(plain_seq, lab):
    """For C/G and A/T the Tm difference is below 0.4 °C — that has to be said in advance [55]."""
    out = snp.design(plain_seq, 600, ("C", "G"), lab)
    hrm = out["assays"].get("hrm")
    assert hrm is not None, "fikstura jest stała, więc brak HRM to regresja"
    assert any("klasy 3" in n or "homozygot" in n for n in hrm["notes"])


def test_tetra_arms_gives_four_primers_and_a_control_band(plain_seq, lab):
    """tetra-ARMS: two outer primers + two allele-specific inner ones, and three
    possible bands on the gel: the control one and one per allele [53]."""
    out = snp.design(plain_seq, 600, ("A", "G"), lab, kinds=["tetra"])
    tetra = out["assays"].get("tetra")
    assert tetra is not None, ("fikstura jest stała, więc brak tetra-ARMS to regresja: "
                               + str(out["errors"]))
    assert set(tetra["inner"]) == {"A", "G"}
    assert set(tetra["outer"]) == {"F", "R"}
    assert set(tetra["sizes"]) == {"control", "A", "G"}
    control = tetra["sizes"]["control"]["product"] if isinstance(
        tetra["sizes"]["control"], dict) else tetra["sizes"]["control"]
    for allele in ("A", "G"):
        band = tetra["sizes"][allele]
        band = band["product"] if isinstance(band, dict) else band
        assert band < control, f"prążek allelu {allele} nie jest krótszy od kontrolnego"


def test_a_failed_assay_states_its_reason(plain_seq, lab):
    """When an assay cannot be designed, the program says why — it does not keep silent."""
    out = snp.design(plain_seq, 600, ("A", "G"), lab,
                     kinds=["arms", "tetra", "hrm"])
    assert out["assays"] or out["errors"]
    for e in out["errors"]:
        assert str(e).strip(), "pusty powód niepowodzenia"


def test_the_design_is_reproducible(plain_seq, lab):
    a = snp.design(plain_seq, 600, ("A", "G"), lab, kinds=["hrm"])
    b = snp.design(plain_seq, 600, ("A", "G"), lab, kinds=["hrm"])
    assert "hrm" in a["assays"], "fikstura jest stała, więc brak HRM to regresja"
    assert a["assays"]["hrm"]["F"]["seq"] == b["assays"]["hrm"]["F"]["seq"]
