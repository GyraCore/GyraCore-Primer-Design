# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""dPCR: Poisson statistics, the confidence interval, saturation, gDNA digestion.

Here the program gives a number (a concentration) and not a proposal to be
checked, so the mathematics has to agree to the digit. The formulas are computed
a second time in the test, independently of the program code.
"""

import math

import pytest

from gyracore_primer.assays import dpcr


def test_the_optimal_lambda_is_the_minimum_of_cv():
    """λ ≈ 1,5936 — minimum CV(λ) = √(e^λ−1)/(λ√n) [64]."""
    f = lambda l: math.sqrt(math.exp(l) - 1) / l
    best = min((f(i / 20000), i / 20000) for i in range(1, 120000))[1]
    assert dpcr.LAMBDA_OPT == pytest.approx(best, abs=1e-4)


def test_z95():
    assert dpcr.Z95 == pytest.approx(1.959963985, abs=1e-6)


@pytest.mark.parametrize("k,n", [(1, 20000), (1200, 20000), (10000, 20000), (19000, 20000)])
def test_the_concentration_agrees_with_the_poisson_formula(k, n):
    vol_nl = 0.85
    r = dpcr.concentration(k, n, vol_nl)
    lam = -math.log(1 - k / n)
    assert r["lambda"] == pytest.approx(lam, abs=5e-5)
    # the partition volume is in nanolitres, so the concentration per microlitre is divided
    # by vol_nl/1000 — a unit conversion is the easiest place to get it wrong
    assert r["copies_per_ul"] == pytest.approx(lam / (vol_nl / 1000.0), rel=1e-3)


def test_the_wilson_interval():
    k, n, vol_nl, z = 1200, 20000, 0.85, 1.959963985
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    lo, hi = (-math.log(1 - centre + half), -math.log(1 - centre - half))
    r = dpcr.concentration(k, n, vol_nl)
    assert r["lambda_ci"][0] == pytest.approx(min(lo, hi), abs=5e-5)
    assert r["lambda_ci"][1] == pytest.approx(max(lo, hi), abs=5e-5)
    assert r["lambda_ci"][0] < r["lambda"] < r["lambda_ci"][1]


def test_saturation_gives_no_number():
    """All partitions positive = lambda infinite; no number may be given."""
    r = dpcr.concentration(20000, 20000, 0.85)
    assert r["lambda"] is None
    assert r["copies_per_ul"] is None
    assert any("nasycen" in n for n in r["notes"])


def test_zero_positives():
    r = dpcr.concentration(0, 20000, 0.85)
    assert r["copies_per_ul"] == 0 or r["copies_per_ul"] is None


def test_zero_partitions_is_an_error():
    with pytest.raises(ValueError):
        dpcr.concentration(0, 0, 0.85)


def test_more_positives_than_partitions_is_an_error():
    with pytest.raises(ValueError):
        dpcr.concentration(30000, 20000, 0.85)


def test_the_dilution_converts_to_the_original_sample():
    """copies_per_ul = the concentration in the reaction; the concentration in the sample is separate."""
    a = dpcr.concentration(1200, 20000, 0.85, dilution=1.0)
    b = dpcr.concentration(1200, 20000, 0.85, dilution=10.0)
    assert b["copies_per_ul"] == pytest.approx(a["copies_per_ul"], rel=1e-9)
    assert b["copies_per_ul_sample"] == pytest.approx(10 * a["copies_per_ul"], rel=1e-4)
    assert "copies_per_ul_sample" not in a       # without a dilution there is no point


def test_the_sample_volume_gives_the_copy_number_in_the_reaction():
    r = dpcr.concentration(1200, 20000, 0.85, sample_ul=20.0)
    assert r["copies_in_reaction"] == pytest.approx(20.0 * r["copies_per_ul"], rel=1e-3)


def test_cv_falls_with_the_number_of_partitions():
    small = dpcr.cv_of(dpcr.LAMBDA_OPT, 1000)
    big = dpcr.cv_of(dpcr.LAMBDA_OPT, 20000)
    assert big < small


def test_the_plan_proposes_a_dilution_in_a_good_range():
    """For a concentrated sample at least one row of the plan falls in the good lambda range."""
    p = dpcr.plan(100000.0)
    good = [r for r in p["rows"] if r["in_range"]]
    assert good, "plan nie podaje żadnego rozcieńczenia w dobrym zakresie"
    for r in good:
        assert dpcr.LAMBDA_GOOD[0] <= r["lambda"] <= dpcr.LAMBDA_GOOD[1]
        assert r["dilution"] >= 1


def test_a_plan_from_zero_is_an_error():
    with pytest.raises(ValueError):
        dpcr.plan(0.0)


def test_the_detection_limit_rises_with_the_number_of_positives():
    d = dpcr.detection_limit()
    assert d["copies_per_ul"][1] < d["copies_per_ul"][3]
    assert "doświadczalnie" in d["note"]


def test_the_digestion_proposes_an_enzyme_that_does_not_cut_the_amplicon():
    """The enzyme for digesting gDNA must not cut inside the amplicon."""
    amp = "GGATCCAAGCTTACGTACGTACGTAAGCTTGGTACCACGT" * 5
    out = dpcr.digest_options(amp)
    assert out["length"] == len(amp)
    assert out["safe"], "żaden enzym nie został uznany za bezpieczny"
    for e in out["safe"]:
        assert e["n"] == 0 and e["pos"] == [], f"{e['name']} tnie amplikon, a jest w „safe”"
    for e in out["cutting"]:
        assert e["n"] > 0, f"{e['name']} nie tnie amplikonu, a jest w „cutting”"
    assert "HindIII" in [e["name"] for e in out["cutting"]]   # AAGCTT jest w amplikonie
