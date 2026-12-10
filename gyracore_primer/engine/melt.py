# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""
gyracore_primer/engine/melt.py — the predicted melt curve of an amplicon (a
Poland–Scheraga statistical model), as in the uMELT [18] and MELTSIM [30]
programs.

The model
---------
* Every base pair of the amplicon is either closed (helix) or open.
* Neighbouring closed pairs give the nearest-neighbour stacking energy (the
  "unified" SantaLucia 1998 parameters [4]) with a salt correction for the
  entropy (0.368·ln[Na⁺] per step [4]); Mg²⁺ is converted to a Na⁺ equivalent
  after von Ahsen (Na⁺ + 120·√(Mg²⁺ − dNTP), mM) [7].
* An internal loop (a bubble) of l open pairs weighs σ·(l + 1)^(−c) —
  cooperativity σ = 1.26·10⁻⁵ (Blake and Delcourt) and the loop exponent c = 1.8
  (the values used in MELTSIM [30, 31]); the ends may unwind without a penalty.
* The first helix carries an initiation cost (SantaLucia 1998 [4]); strand
  dissociation is a bimolecular equilibrium at the PCR product concentration
  (0.5 µM by default).
* The partition function is computed exactly, by forward and backward recursion
  (Poland-type recursions [32]; O(N²) — a fraction of a second for qPCR
  amplicons; faster O(N) variants were described by Tøstesen [32]), for all
  temperatures at once (numpy).

The result: the helix fraction θ(T), the melt curve −dθ/dT (what an HRM
instrument shows as −dF/dT), the peak temperature (Tm), the number of peaks and
a melting map — the temperature at which every position of the amplicon has a
50 % chance of being open.

Limits: this is a prediction, not a measurement. The shape of the peaks depends
on the loop parameters, and their position on the buffer composition and the
dye; instruments and buffers shift the Tm by 1–3 °C. What matters is the number
and spacing of the peaks, not the exact Tm.
"""

import math
from typing import Dict, List, Optional

try:
    import numpy as np
    HAVE_NUMPY = True
except ImportError:                                          # okno w Windows bez numpy
    HAVE_NUMPY = False

R = 1.98720425864083e-3                                      # kcal/(mol·K)
SIGMA = 1.26e-5                                              # cooperativity [30, 31]
LOOP_C = 1.8                                                 # loop exponent [30, 31]
CT_M = 0.5e-6                                                # product concentration [M]
T_MIN, T_MAX, T_STEP = 60.0, 100.0, 0.1                     # °C

# SantaLucia 1998 „unified”: ΔH [kcal/mol], ΔS [cal/(mol·K)], krok 5′→3′ / komplementarny
NN = {
    "AA": (-7.9, -22.2), "TT": (-7.9, -22.2),
    "AT": (-7.2, -20.4),
    "TA": (-7.2, -21.3),
    "CA": (-8.5, -22.7), "TG": (-8.5, -22.7),
    "GT": (-8.4, -22.4), "AC": (-8.4, -22.4),
    "CT": (-7.8, -21.0), "AG": (-7.8, -21.0),
    "GA": (-8.2, -22.2), "TC": (-8.2, -22.2),
    "CG": (-10.6, -27.2),
    "GC": (-9.8, -24.4),
    "GG": (-8.0, -19.9), "CC": (-8.0, -19.9),
}
INIT = (0.2, -5.7)                                           # inicjacja helisy
TERM_AT = (2.2, 6.9)                                         # koniec A·T


def na_equivalent(mv_mM: float, mg_mM: float, dntp_mM: float) -> float:
    """The Na⁺ equivalent [M] after von Ahsen 2001 [7]."""
    free_mg = max(0.0, mg_mM - dntp_mM)
    return max(1e-4, (mv_mM + 120.0 * math.sqrt(free_mg)) / 1000.0)


def _logsumexp(a, axis=0):
    m = np.max(a, axis=axis)
    m = np.where(np.isfinite(m), m, 0.0)
    return m + np.log(np.sum(np.exp(a - np.expand_dims(m, axis)), axis=axis))


def melt(seq: str, mv: float = 50.0, mg: float = 3.0, dntp: float = 0.8,
         ct: float = CT_M, sigma: float = SIGMA, loop_c: float = LOOP_C,
         t_min: float = T_MIN, t_max: float = T_MAX, t_step: float = T_STEP) -> Optional[dict]:
    """The melt curve of a double-stranded amplicon with sequence seq (the sense
    strand). Returns a dict with the temperatures, θ(T), −dθ/dT, the peaks and
    the melting map."""
    if not HAVE_NUMPY:
        return None
    seq = "".join(c for c in (seq or "").upper() if c in "ACGT")
    n = len(seq)
    if n < 20:
        return None
    temps = np.arange(t_min, t_max + 1e-9, t_step)
    TK = temps + 273.15
    RT = R * TK                                              # (nT,)
    na = na_equivalent(mv, mg, dntp)
    salt = 0.368 * math.log(na)                              # e.u. na krok [4]
    dh = np.array([NN[seq[i:i + 2]][0] for i in range(n - 1)])
    ds = np.array([NN[seq[i:i + 2]][1] for i in range(n - 1)]) + salt
    # log stacking weights: ln s = −ΔG/RT = −(ΔH − TΔS)/RT   (nsteps, nT)
    ln_s = -(dh[:, None] - TK[None, :] * ds[:, None] / 1000.0) / RT[None, :]
    # initiation + the A·T end penalty on both sides of the helix (an
    # approximation: the ends of the molecule)
    ih, is_ = INIT
    for end in (seq[0], seq[-1]):
        if end in "AT":
            ih += TERM_AT[0]
            is_ += TERM_AT[1]
    ln_init = -(ih - TK * is_ / 1000.0) / RT                 # (nT,)
    lsig = math.log(sigma)
    ln_loop = lsig - loop_c * np.log(np.arange(2, n + 2, dtype=float))   # l = 1..n

    # forward: F[i] = ln Σ of configurations 0..i with pair i closed
    F = np.empty((n, len(temps)))
    for i in range(n):
        terms = [ln_init]
        if i >= 1:
            terms.append(F[i - 1] + ln_s[i - 1])
        if i >= 2:
            j = np.arange(0, i - 1)
            terms.append(_logsumexp(F[:i - 1] + ln_loop[(i - j - 2)][:, None], axis=0))
        F[i] = _logsumexp(np.vstack(terms), axis=0)
    # backward: B[i] = ln Σ of configurations i..n−1 with pair i closed (free end)
    B = np.empty((n, len(temps)))
    for i in range(n - 1, -1, -1):
        terms = [np.zeros(len(temps))]
        if i <= n - 2:
            terms.append(B[i + 1] + ln_s[i])
        if i <= n - 3:
            j = np.arange(i + 2, n)
            terms.append(_logsumexp(B[i + 2:] + ln_loop[(j - i - 2)][:, None], axis=0))
        B[i] = _logsumexp(np.vstack(terms), axis=0)
    lnZ = _logsumexp(F, axis=0)                              # molecules with ≥ 1 closed pair
    p_closed = np.exp(F + B - lnZ[None, :])                  # (n, nT), warunkowo: dupleks
    h_bound = p_closed.mean(axis=0)
    # dysocjacja nici: K = Z (stan standardowy 1 M), dupleks niesamokomplementarny
    x = np.exp(np.clip(lnZ + math.log(ct / 2.0), -700, 700))
    frac_duplex = np.where(x > 1e-12, (1 + 2 * x - np.sqrt(1 + 4 * x)) / (2 * np.maximum(x, 1e-300)),
                           x)
    theta = frac_duplex * h_bound
    deriv = -np.gradient(theta, temps)
    k = max(1, int(round(0.5 / t_step)))                     # smoothing ±0.25 °C
    kern = np.ones(2 * k + 1) / (2 * k + 1)
    deriv_s = np.convolve(deriv, kern, mode="same")
    peaks = find_peaks(temps, deriv_s)
    # the melting map: the T at which P(open) = 0.5, for every position
    p_open = 1.0 - p_closed * frac_duplex[None, :]
    tmap = []
    for i in range(n):
        idx = np.nonzero(p_open[i] >= 0.5)[0]
        if len(idx) == 0 or idx[0] == 0:          # already open at the lowest T (an end)
            tmap.append(None)
        else:
            tmap.append(round(float(temps[idx[0]]), 1))
    return {"temps": temps, "theta": theta, "deriv": deriv_s, "peaks": peaks,
            "tm": peaks[0]["t"] if peaks else None, "map": tmap, "na_eq": na,
            "n": n, "gc": round(100.0 * sum(c in "GC" for c in seq) / n, 1)}


def find_peaks(temps, y, min_rel: float = 0.08, min_sep: float = 0.8) -> List[dict]:
    """The peaks of the −dθ/dT curve: local maxima at least min_rel·max high and
    with a clear dip between them; sorted from the highest. A shoulder (peaks
    closer than min_sep or without a clear valley) counts as one peak."""
    ymax = float(np.max(y)) if len(y) else 0.0
    if ymax <= 0:
        return []
    cand = [i for i in range(1, len(y) - 1)
            if y[i] >= y[i - 1] and y[i] > y[i + 1] and y[i] >= min_rel * ymax]
    peaks: List[int] = []
    for i in sorted(cand, key=lambda k: -y[k]):
        ok = True
        for j in peaks:
            lo, hi = sorted((i, j))
            valley = float(np.min(y[lo:hi + 1]))
            if abs(temps[i] - temps[j]) < min_sep or valley > 0.85 * min(y[i], y[j]):
                ok = False
                break
        if ok:
            peaks.append(i)
    return [{"t": round(float(temps[i]), 1), "h": round(float(y[i] / ymax), 3)} for i in peaks]


def summary(seq: str, mv: float, mg: float, dntp: float) -> Optional[Dict]:
    """A compact result to store in primers.json: the Tm, the peaks and the curve
    every 0.2 °C over the range where something happens."""
    r = melt(seq, mv=mv, mg=mg, dntp=dntp)
    if r is None:
        return None
    t, d = r["temps"], r["deriv"]
    ymax = float(d.max()) or 1.0
    active = np.nonzero(d >= 0.01 * ymax)[0]
    lo = max(0, int(active[0]) - 30) if len(active) else 0
    hi = min(len(t) - 1, int(active[-1]) + 30) if len(active) else len(t) - 1
    step = max(1, int(round(0.2 / T_STEP)))
    curve = [[round(float(t[i]), 1), round(float(d[i] / ymax), 3)]
             for i in range(lo, hi + 1, step)]
    main = r["peaks"][0] if r["peaks"] else None
    others = r["peaks"][1:]
    return {"tm": main["t"] if main else None,
            "peaks": r["peaks"], "n_peaks": len(r["peaks"]),
            "curve": curve, "map": r["map"], "na_eq_mM": round(r["na_eq"] * 1000, 1),
            "second_peak": others[0] if others else None,
            "model": f"Poland–Scheraga, SantaLucia 1998, σ={SIGMA:g}, c={LOOP_C:g}"}
