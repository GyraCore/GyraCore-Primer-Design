# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""
gyracore_primer/assays/dpcr.py — digital PCR (dPCR): the concentration from
Poisson statistics, a dilution plan and the choice of an enzyme for digesting
genomic DNA.

In dPCR the reaction is split into partitions; after amplification the positive
partitions are counted. At a concentration of λ copies per partition the
probability that a partition is empty is e^(−λ), so from the fraction of
positive partitions p:

    λ = −ln(1 − p),    concentration = λ / partition volume

Uncertainty: var(λ̂) = (e^λ − 1) / n (the delta method for λ̂ = −ln(1 − p̂)),
hence CV = √(e^λ − 1) / (λ·√n). The CV is smallest at λ ≈ 1.59 — at a very low
λ too few positive partitions are counted, at a very high one too few negative
ones [64]. The program computes the confidence interval from the Wilson interval
for p and transforms it with λ = −ln(1 − p) (the transformation is increasing,
so the ends map to the ends).

Reporting: dMIQE2020 [62] (previously dMIQE 2013 [63]) — it asks for, among
other things, the number of partitions analysed and in total, the partition
volume, the concentration with its confidence interval and how the threshold was
set.
"""

import math
from typing import List, Optional, Tuple

Z95 = 1.959963984540054             # the 0.975 quantile of the normal distribution
LAMBDA_OPT = 1.5936242600400402     # λ o najmniejszym CV (minimum √(e^λ−1)/λ)
LAMBDA_GOOD = (0.1, 5.0)            # the working range: outside it the CV grows fast
DEFAULT_PARTITION_NL = 0.85         # nL — CHECK this in your instrument's manual
DEFAULT_PARTITIONS = 20000


def _wilson(k: int, n: int, z: float = Z95) -> Tuple[float, float]:
    """The Wilson interval for the fraction k/n — works at k = 0 and k = n too."""
    if n <= 0:
        return 0.0, 1.0
    p = k / n
    d = 1.0 + z * z / n
    c = p + z * z / (2 * n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return max(0.0, (c - half) / d), min(1.0, (c + half) / d)


def cv_of(lam: float, n: int) -> Optional[float]:
    """The coefficient of variation of the λ estimate (volume uncertainty aside)."""
    if lam <= 0 or n <= 0:
        return None
    return math.sqrt(math.expm1(lam) / n) / lam


def concentration(positives: int, partitions: int,
                  partition_nl: float = DEFAULT_PARTITION_NL,
                  dilution: float = 1.0, sample_ul: Optional[float] = None) -> dict:
    """The concentration from the number of positive partitions.

    positives — positive partitions, partitions — partitions analysed (not the
    total), partition_nl — the partition volume in nL (from the instrument's
    manual), dilution — how many times the sample was diluted before the
    reaction, sample_ul — the sample volume in the reaction (to convert to the
    whole reaction).
    """
    n, k = int(partitions), int(positives)
    if n <= 0:
        raise ValueError("liczba partycji musi być większa od zera")
    if not (0 <= k <= n):
        raise ValueError("partycji dodatnich nie może być więcej niż analizowanych")
    if partition_nl <= 0:
        raise ValueError("objętość partycji musi być większa od zera")
    notes: List[str] = []
    p = k / n
    vol_ul = partition_nl / 1000.0                      # nL → µL
    p_lo, p_hi = _wilson(k, n)
    lam = -math.log1p(-p) if p < 1 else None
    lam_lo = -math.log1p(-p_lo)
    lam_hi = -math.log1p(-p_hi) if p_hi < 1 else None
    if k == 0:
        notes.append("zero partycji dodatnich — podana wartość to tylko górna granica "
                     "(z przedziału ufności); wynik oznacz jako „poniżej granicy wykrycia”")
    if k == n:
        notes.append("wszystkie partycje dodatnie — stężenia nie da się policzyć (nasycenie); "
                     "rozcieńcz próbkę i powtórz")
    conc = None if lam is None else lam / vol_ul        # kopie/µL w reakcji
    out = {
        "positives": k, "partitions": n, "fraction": round(p, 6),
        "partition_nl": partition_nl, "dilution": float(dilution or 1.0),
        "lambda": None if lam is None else round(lam, 5),
        "lambda_ci": [round(lam_lo, 5), None if lam_hi is None else round(lam_hi, 5)],
        "copies_per_ul": None if conc is None else round(conc, 4),
        "ci": [round(lam_lo / vol_ul, 4),
               None if lam_hi is None else round(lam_hi / vol_ul, 4)],
        "cv": None if lam is None or lam <= 0 else round(100.0 * cv_of(lam, n), 2),
        "notes": notes,
    }
    if conc is not None and out["dilution"] != 1.0:
        out["copies_per_ul_sample"] = round(conc * out["dilution"], 4)
        out["ci_sample"] = [round(out["ci"][0] * out["dilution"], 4),
                            None if out["ci"][1] is None
                            else round(out["ci"][1] * out["dilution"], 4)]
    if sample_ul:
        if conc is not None:
            out["copies_in_reaction"] = round(conc * float(sample_ul), 1)
        out["sample_ul"] = float(sample_ul)
    if lam is not None and 0 < lam < LAMBDA_GOOD[0]:
        notes.append(f"λ = {lam:.3f} kopii na partycję — mało; przy tak małym stężeniu wynik "
                     f"ma dużą niepewność (CV ≈ {out['cv']:.0f} %). Daj więcej próbki albo "
                     "zwiększ liczbę partycji [64]")
    elif lam is not None and lam > LAMBDA_GOOD[1]:
        notes.append(f"λ = {lam:.2f} kopii na partycję — dużo; blisko nasycenia rośnie wpływ "
                     "błędu progu. Rozcieńcz próbkę (najlepiej tak, by λ było w okolicach "
                     f"{LAMBDA_OPT:.1f}) [64]")
    notes.append("do publikacji podaj liczbę partycji analizowanych i całkowitych, objętość "
                 "partycji, sposób ustawienia progu i stężenie z przedziałem ufności "
                 "(dMIQE2020) [62]")
    return out


def plan(copies_per_ul: float, partitions: int = DEFAULT_PARTITIONS,
         partition_nl: float = DEFAULT_PARTITION_NL, sample_ul: float = 1.0) -> dict:
    """What to expect at a given concentration and which dilution to choose."""
    if copies_per_ul <= 0:
        raise ValueError("stężenie musi być większe od zera")
    if partitions <= 0 or partition_nl <= 0:
        raise ValueError("liczba partycji i objętość partycji muszą być większe od zera")
    vol_ul = partition_nl / 1000.0
    # λ if the whole sample went into a reaction of volume partitions × vol
    react_ul = partitions * vol_ul
    lam = copies_per_ul * float(sample_ul) / react_ul
    rows = []
    for d in (1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000):
        l2 = lam / d
        if l2 > 20 or l2 < 1e-4:
            continue
        p2 = 1 - math.exp(-l2)
        rows.append({"dilution": d, "lambda": round(l2, 4),
                     "positives": int(round(p2 * partitions)),
                     "fraction": round(p2, 4),
                     "cv": round(100.0 * cv_of(l2, partitions), 2),
                     "in_range": LAMBDA_GOOD[0] <= l2 <= LAMBDA_GOOD[1]})
    best = min(rows, key=lambda r: abs(math.log(r["lambda"] / LAMBDA_OPT))) if rows else None
    notes: List[str] = []
    if best:
        notes.append(f"najbliżej optimum (λ ≈ {LAMBDA_OPT:.2f}) jest rozcieńczenie "
                     f"{best['dilution']}× — λ = {best['lambda']:.2f}, oczekiwane "
                     f"{best['positives']} partycji dodatnich, CV ≈ {best['cv']:.1f} %")
    notes.append(f"reakcja o {partitions} partycjach po {partition_nl:g} nL to "
                 f"{react_ul:.1f} µL w partycjach — sprawdź w instrukcji aparatu, ile z "
                 "objętości reakcji faktycznie trafia do partycji")
    return {"copies_per_ul": float(copies_per_ul), "partitions": int(partitions),
            "partition_nl": float(partition_nl), "sample_ul": float(sample_ul),
            "lambda": round(lam, 4), "rows": rows, "best": best, "notes": notes}


def detection_limit(partitions: int = DEFAULT_PARTITIONS,
                    partition_nl: float = DEFAULT_PARTITION_NL) -> dict:
    """What one and three positive partitions mean at a given partition count."""
    vol_ul = partition_nl / 1000.0
    out = {}
    for k in (1, 3):
        lam = -math.log1p(-k / partitions)
        out[k] = round(lam / vol_ul, 4)
    return {"partitions": int(partitions), "partition_nl": float(partition_nl),
            "copies_per_ul": out,
            "note": "jedna partycja dodatnia to najmniejszy możliwy sygnał — granicę wykrycia "
                    "wyznacza się doświadczalnie z kontroli bez matrycy, nie z tego wzoru [62]"}


# ── trawienie DNA genomowego ────────────────────────────────────────────────
#: enzymes often used to digest gDNA before dPCR (4- and 6-base sites)
DIGEST_CANDIDATES = ("HindIII", "EcoRI", "MseI", "AluI", "HaeIII", "RsaI", "DpnII",
                     "MboI", "CviQI", "BamHI", "XhoI", "EcoRV", "TaqI", "HpyCH4V")


def digest_options(amplicon: str, candidates=DIGEST_CANDIDATES) -> dict:
    """Which enzymes do NOT cut inside the amplicon (so they can digest genomic
    DNA before dPCR) and which do. Sites from REBASE via Biopython [50]."""
    seq = "".join(c for c in (amplicon or "").upper() if c.isalpha())
    if len(seq) < 40:
        raise ValueError("podaj sekwencję amplikonu (co najmniej 40 nt)")
    from gyracore_primer.assays import cloning
    safe, cutting, unknown = [], [], []
    for name in candidates:
        info = cloning.enzyme_info(name)
        if info is None:
            unknown.append(name)
            continue
        hits = cloning.enzyme_sites(name, seq)
        row = {"name": info["name"], "site": info["site"], "n": len(hits),
               "pos": hits[:6]}
        (cutting if hits else safe).append(row)
    return {"length": len(seq), "safe": safe, "cutting": cutting, "unknown": unknown,
            "notes": ["trawienie DNA genomowego enzymem, który NIE tnie w amplikonie, "
                      "rozdziela kopie leżące blisko siebie i zmniejsza lepkość próbki — "
                      "bez tego kopie w jednej cząsteczce trafiają do jednej partycji i "
                      "stężenie wychodzi zaniżone",
                      "sprawdź też, czy enzym tnie wystarczająco często w całym genomie "
                      "(miejsce 4-zasadowe tnie gęściej niż 6-zasadowe) i czy bufor pasuje "
                      "do mieszaniny dPCR",
                      "przy RNA (RT-dPCR) trawienie nie jest potrzebne"]}


REFERENCES = [
    ("[62]", "dMIQE Group; Huggett JF. The Digital MIQE Guidelines Update: Minimum "
             "Information for Publication of Quantitative Digital PCR Experiments for 2020. "
             "Clin Chem 2020;66(8):1012–1029."),
    ("[63]", "Huggett JF, Foy CA, Benes V, et al. The digital MIQE guidelines: Minimum "
             "Information for Publication of Quantitative Digital PCR Experiments. Clin Chem "
             "2013;59(6):892–902."),
    ("[64]", "Dube S, Qin J, Ramakrishnan R. Mathematical analysis of copy number variation in "
             "a DNA sample using digital PCR on a nanofluidic device. PLoS One 2008;3(8):e2876."),
    ("[65]", "Whale AS, Huggett JF, Tzonev S. Fundamentals of multiplexing with digital PCR. "
             "Biomol Detect Quantif 2016;10:15–23."),
]
