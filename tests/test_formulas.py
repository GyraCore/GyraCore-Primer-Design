# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""Whether the program computes what it promises — every formula computed a second time.

The other tests check whether the result has the right shape and holds no
nonsense. These check the computation itself: the formula from the publication is
written out here once more, independently of the program code, and both ways have
to give the same number. That is what makes the reviewer pack truthful — it shows
the code, and that code computes what the methodology describes.

Sources of the formulas:
  * lambda = -ln(1 - p), CV = sqrt(e^lambda - 1)/(lambda*sqrt(n)) — Dube 2008 [64], dMIQE2020 [62],
  * the Wilson interval for a proportion — Wilson 1927,
  * Tm by the nearest-neighbour method — SantaLucia 1998 (unified) [3],
  * the Na⁺ equivalent — von Ahsen 2001 [7],
  * the SNP classes — Reed and Wittwer [55],
  * observed/expected CpG — Gardiner-Garden and Frommer [59].
"""
import math
import random
import re

import pytest

LAB = {"lab_mg": 3.0, "lab_primer_nm": 500.0, "lab_dntp": 0.8, "lab_mv": 50.0}


# ── dPCR: the Poisson distribution ───────────────────────────────────────────
def test_dpcr_lambda_and_concentration():
    from gyracore_primer.assays import dpcr
    r = dpcr.concentration(4800, 20000, 0.85, 1.0, None)
    p = 4800 / 20000
    lam = -math.log(1 - p)
    assert r["lambda"] == pytest.approx(lam, abs=1e-4)
    # the concentration in the reaction = lambda / the partition volume (0.85 nL = 0.00085 uL)
    assert r["copies_per_ul"] == pytest.approx(lam / 0.85e-3, abs=0.01)


def test_dpcr_wilson_interval():
    from gyracore_primer.assays import dpcr
    r = dpcr.concentration(4800, 20000, 0.85)
    z, n, p = 1.959963984540054, 20000, 0.24
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    lo, hi = (c - half) / d, (c + half) / d
    # the transformation lambda = -ln(1 - p) is increasing, so the ends map to the ends
    assert r["lambda_ci"][0] == pytest.approx(-math.log(1 - lo), abs=1e-4)
    assert r["lambda_ci"][1] == pytest.approx(-math.log(1 - hi), abs=1e-4)
    assert r["ci"][0] == pytest.approx(-math.log(1 - lo) / 0.85e-3, abs=0.02)


def test_dpcr_cv_and_optimal_lambda():
    from gyracore_primer.assays import dpcr
    r = dpcr.concentration(4800, 20000, 0.85)
    lam = -math.log(1 - 0.24)
    assert r["cv"] == pytest.approx(
        100 * math.sqrt(math.exp(lam) - 1) / (lam * math.sqrt(20000)), abs=0.01)
    # λ o najmniejszym CV: minimum f(λ) = √(e^λ − 1)/λ, policzone przeszukaniem
    best = min((math.sqrt(math.exp(x / 10000) - 1) / (x / 10000), x / 10000)
               for x in range(1000, 50000))[1]
    assert dpcr.LAMBDA_OPT == pytest.approx(best, abs=1e-3)


def test_dpcr_edges_and_dilution():
    from gyracore_primer.assays import dpcr
    assert dpcr.concentration(0, 20000, 0.85)["copies_per_ul"] == 0.0
    assert dpcr.concentration(0, 20000, 0.85)["ci"][1] > 0      # the upper bound only
    assert dpcr.concentration(20000, 20000, 0.85)["copies_per_ul"] is None
    r1 = dpcr.concentration(4800, 20000, 0.85, 1.0)
    r10 = dpcr.concentration(4800, 20000, 0.85, 10.0)
    # the same in the reaction; the dilution converts it to the concentration in the sample
    assert r10["copies_per_ul"] == r1["copies_per_ul"]
    assert r10["copies_per_ul_sample"] == pytest.approx(10 * r1["copies_per_ul"], abs=0.01)


# ── Tm: the nearest neighbours ───────────────────────────────────────────────
NN = {"AA": (-7.9, -22.2), "TT": (-7.9, -22.2), "AT": (-7.2, -20.4), "TA": (-7.2, -21.3),
      "CA": (-8.5, -22.7), "TG": (-8.5, -22.7), "GT": (-8.4, -22.4), "AC": (-8.4, -22.4),
      "CT": (-7.8, -21.0), "AG": (-7.8, -21.0), "GA": (-8.2, -22.2), "TC": (-8.2, -22.2),
      "CG": (-10.6, -27.2), "GC": (-9.8, -24.4), "GG": (-8.0, -19.9), "CC": (-8.0, -19.9)}
INIT = {"G": (0.1, -2.8), "C": (0.1, -2.8), "A": (2.3, 4.1), "T": (2.3, 4.1)}


def tm_nn(s, na_mM=50.0, conc_nM=50.0):
    """Tm after SantaLucia 1998 (unified) with the salt correction — the formula written out."""
    dh = ds = 0.0
    for a, b in (INIT[s[0]], INIT[s[-1]]):
        dh += a
        ds += b
    for i in range(len(s) - 1):
        a, b = NN[s[i:i + 2]]
        dh += a
        ds += b
    ds += 0.368 * (len(s) - 1) * math.log(na_mM / 1000.0)
    ct = conc_nM * 1e-9 / 4.0                       # oligo niesamokomplementarne
    return (1000.0 * dh) / (ds + 1.987 * math.log(ct)) - 273.15


@pytest.mark.parametrize("seq", [
    "ACGTTGCAAGCTTGCAAGCTGA", "GTGAACCATGAGAAGTATGACAA", "ATCGATCGATCGATCGATCG",
    "TTGGCCAATTGGCCAATTGGCC"])
def test_tm_agrees_with_santalucia(seq):
    """The Tm from primer3 has to agree with the published formula to the hundredth of a degree."""
    primer3 = pytest.importorskip("primer3")
    got = primer3.calc_tm(seq, mv_conc=50, dv_conc=0, dntp_conc=0, dna_conc=50)
    assert got == pytest.approx(tm_nn(seq), abs=0.01)


def test_the_program_tm_is_computed_in_primer3_conditions():
    """“Tm as in Primer3” means the default conditions of the Primer3 program — with Mg and dNTP."""
    primer3 = pytest.importorskip("primer3")
    from gyracore_primer.assays import oligo
    seq = "ACGTTGCAAGCTTGCAAGCTGA"
    o = oligo.analyze([seq], ["primer"], LAB)["oligos"][0]
    assert o["tm_p3"] == pytest.approx(round(primer3.calc_tm(seq, **oligo.P3_DEFAULT), 1))
    # divalent ions raise the Tm — without them the pure NN value comes out
    assert o["tm_p3"] > tm_nn(seq)
    # the Tm in reaction conditions is computed with Mg and the primer concentration from the form
    assert o["tm_lab"] == pytest.approx(round(primer3.calc_tm(
        seq, mv_conc=50.0, dv_conc=3.0, dntp_conc=0.8, dna_conc=500.0), 1))


def test_gc_and_repeats():
    from gyracore_primer.assays import oligo
    seq = "ACGTTGCAAGCTTGCAAGCTGA"
    o = oligo.analyze([seq], ["primer"], LAB)["oligos"][0]
    assert o["gc"] == pytest.approx(100 * sum(c in "GC" for c in seq) / len(seq), abs=0.05)
    assert o["poly_x"] == max(len(g) for g in re.findall(r"(A+|C+|G+|T+)", seq))
    assert o["len"] == len(seq)


def test_sodium_equivalent_von_ahsen():
    """[Na⁺]eq = [Na⁺] + 120·√([Mg²⁺] − [dNTP]); funkcja zwraca mole na litr."""
    from gyracore_primer.engine import melt
    assert melt.na_equivalent(50.0, 3.0, 0.8) == pytest.approx(
        (50.0 + 120 * math.sqrt(3.0 - 0.8)) / 1000.0, rel=1e-6)
    assert melt.na_equivalent(50.0, 0.0, 0.0) == pytest.approx(0.05, rel=1e-9)


# ── metylacja ────────────────────────────────────────────────────────────────
def test_bisulfite_conversion():
    from gyracore_primer.assays import methyl
    s = "AACGTTCCGGAC"
    assert methyl.convert(s, methylated=False) == "".join(
        "T" if c == "C" else c for c in s)
    want = "".join("C" if (c == "C" and s[i + 1:i + 2] == "G")
                   else ("T" if c == "C" else c) for i, c in enumerate(s))
    assert methyl.convert(s, methylated=True) == want
    rc = "".join({"A": "T", "T": "A", "C": "G", "G": "C"}[c] for c in reversed(s))
    assert methyl.convert(s, strand="bottom") == "".join(
        "T" if c == "C" else c for c in rc)
    assert methyl.cpg_positions(s) == [i for i in range(len(s) - 1)
                                       if s[i:i + 2] == "CG"]


def test_cpg_island_obs_exp():
    """obs/exp = CpG · N / (C · G) — kryterium Gardiner-Garden i Frommer."""
    from gyracore_primer.assays import methyl
    win = "CG" * 100
    isl = methyl.cpg_islands(win)
    assert isl, "okno z samych CpG musi być wyspą"
    ncg = sum(1 for i in range(len(win) - 1) if win[i:i + 2] == "CG")
    assert isl[0]["oe"] == pytest.approx(
        ncg * len(win) / (win.count("C") * win.count("G")), abs=0.01)
    assert isl[0]["gc"] == pytest.approx(100.0, abs=0.05)
    assert methyl.cpg_islands("ATATATATAT" * 30) == []


# ── SNP ──────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("alleles,cls_of_snp", [
    (("C", "T"), 1), (("A", "G"), 1), (("C", "A"), 2), (("G", "T"), 2),
    (("C", "G"), 3), (("A", "T"), 4)])
def test_snp_classes_reed_wittwer(alleles, cls_of_snp):
    """Classes 1-2 change the base pair, 3 (C/G) and 4 (A/T) keep it."""
    from gyracore_primer.assays import snp
    assert snp.snp_class(alleles) == cls_of_snp


def test_reading_a_marked_snp():
    from gyracore_primer.assays import snp
    seq, pos, alleles, _n = snp.parse_marked("ACGTACGT[A/G]TTCAGGTT")
    assert seq == "ACGTACGTATTCAGGTT"
    assert pos == 8 and seq[pos] == "A" and alleles == ("A", "G")
    seq2, pos2, alleles2, _n2 = snp.parse_marked("ACGTACGTRTTCAGGTT")   # IUPAC R = A/G
    assert (seq2, pos2, alleles2) == (seq, pos, alleles)


# ── klonowanie ───────────────────────────────────────────────────────────────
def test_orf_from_the_annotation_and_the_primer_tail():
    from gyracore_primer.assays import cloning
    orf = "ATG" + "GCT" * 10 + "TAA"
    lo, hi, notes = cloning.orf_from_cds(orf, 0, len(orf))      # 0-based, half-open
    assert orf[lo:lo + 3] == "ATG" and orf[hi - 3:hi] == "TAA"
    assert (hi - lo) % 3 == 0 and notes == []
    assert any("ATG" in u for u in cloning.orf_from_cds("GCT" * 11 + "TAA", 0, 36)[2])
    assert any("stop" in u for u in cloning.orf_from_cds("ATGGCTTAAGCTGCTTAA", 0, 18)[2])


def test_a_cloning_primer_has_a_site_and_protection():
    from gyracore_primer.assays import cloning
    pr = cloning.build_primer("GCTGCTGCTGCTGCTGCTGC", "EcoRI", "", LAB, 6)
    assert pr["seq"].index("GAATTC") == 6          # 6 zasad ochronnych przed miejscem
    assert pr["seq"].endswith("GCTGCTGCTGCTGCTGCTGC")


# ── Sanger ───────────────────────────────────────────────────────────────────
def test_sanger_covers_the_whole_insert():
    from gyracore_primer.assays import sanger
    random.seed(7)
    tpl = "".join(random.choice("ACGT") for _ in range(3000))
    pl = sanger.plan(tpl, LAB, read_usable=700, both_strands=False)
    starts = [p["covers"][0] for p in pl["primers"]]
    assert pl["covered"] == pl["length"] and pl["gaps"] == []
    assert all(b - a <= 700 for a, b in zip(starts, starts[1:]))


def test_sanger_says_plainly_when_the_template_repeats():
    """On a template where the binding site repeats there is no primer — the
    program is to say so, and not give a primer that will sit in several
    places."""
    from gyracore_primer.assays import sanger
    pl = sanger.plan("ACGT" * 750, LAB, read_usable=700, both_strands=False)
    assert pl["gaps"], "plan na powtarzalnej matrycy nie może być pełny"
    assert any("powtarza" in n for n in pl["notes"])
