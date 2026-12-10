# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""
gyracore_primer/engine/compat.py — compatibility of primers from different genes
in one reaction (a multiplex) or on one plate with the same master mix.

For the best pair of each gene (the F and R primers and the probe, if there is
one) the program computes the interactions of EVERY oligonucleotide with every
oligonucleotide of ANOTHER gene: the heterodimer (Tm, the Primer3 / SantaLucia
thermodynamic model) and the 3′-anchored dimer (a dimer the polymerase can
extend — the source of "primer-dimer" products). Conditions: Mg²⁺, K⁺, dNTP and
the primer concentration from the project's master-mix card. Thresholds as in
the project profile (strict: dimer ≤ 40 °C, 3′ dimer ≤ 30 °C; standard:
45 / 35 °C).

Interactions inside a single pair are judged separately, during design.
"""

import json
import os
from typing import Dict, List, Optional

COMPAT_FILE = "primer_compatibility.json"
THRESHOLDS = {"restrykcyjny": (40.0, 30.0), "standard": (45.0, 35.0)}


def _oligos(items: List[dict]) -> List[dict]:
    out = []
    for d in items:
        pairs = d.get("pairs") or []
        if not pairs:
            continue
        p = next((x for x in pairs if x.get("recommended")), pairs[0])
        sym = d.get("symbol") or d.get("query") or "?"
        out.append({"gene": sym, "name": f"{sym}_F", "seq": p["left_seq"]})
        out.append({"gene": sym, "name": f"{sym}_R", "seq": p["right_seq"]})
        if p.get("probe_seq"):
            out.append({"gene": sym, "name": f"{sym}_P", "seq": p["probe_seq"], "probe": True})
    return out


def compute(items: List[dict]) -> Optional[dict]:
    """The gene-by-gene interaction matrix, or None (no primer3 / < 2 genes)."""
    try:
        import primer3
    except ImportError:
        return None
    oligos = _oligos(items)
    genes = sorted({o["gene"] for o in oligos})
    if len(genes) < 2:
        return {"genes": genes, "pairs": [], "n_checked": 0, "flagged": 0,
                "max_dimer_tm": None, "max_end_tm": None}
    lab = (items[0].get("lab") or {}) if items else {}
    profile = (items[0].get("profile") or "restrykcyjny") if items else "restrykcyjny"
    max_dimer, max_end = THRESHOLDS.get(profile, THRESHOLDS["restrykcyjny"])
    kw = dict(mv_conc=float(lab.get("mv", 50.0)), dv_conc=float(lab.get("mg", 3.0)),
              dntp_conc=float(lab.get("dntp", 0.8)), dna_conc=float(lab.get("primer_nm", 500.0)))
    het = getattr(primer3, "calc_heterodimer", None) or primer3.bindings.calc_heterodimer
    end = getattr(primer3, "calc_end_stability", None) or primer3.bindings.calc_end_stability
    rows = []
    for i, a in enumerate(oligos):
        for b in oligos[i + 1:]:
            if a["gene"] == b["gene"]:
                continue
            try:
                h = het(a["seq"], b["seq"], **kw).tm
                e1 = end(a["seq"], b["seq"], **kw).tm
                e2 = end(b["seq"], a["seq"], **kw).tm
            except Exception:                                # noqa: BLE001
                continue
            e = max(e1, e2)
            # a probe is not extended (its 3′ end is blocked) — for pairs with a probe
            # only the primer→probe dimer counts (the primer extended on the probe)
            if a.get("probe") and b.get("probe"):
                e = 0.0
            elif a.get("probe"):
                e = e2
            elif b.get("probe"):
                e = e1
            flag = []
            if h > max_dimer:
                flag.append("dimer")
            if e > max_end:
                flag.append("dimer 3′")
            rows.append({"a": a["name"], "b": b["name"], "ga": a["gene"], "gb": b["gene"],
                         "dimer_tm": round(max(0.0, h), 1), "end_tm": round(max(0.0, e), 1),
                         "flag": flag})
    rows.sort(key=lambda r: (not r["flag"], -max(r["dimer_tm"], r["end_tm"])))
    # the gene × gene matrix: the worst interaction as a margin to the threshold [°C]
    # (> 0 — the threshold is exceeded, -5...0 — close to it)
    worst: Dict[str, float] = {}
    for r in rows:
        k = "|".join(sorted((r["ga"], r["gb"])))
        m = max(r["dimer_tm"] - max_dimer, r["end_tm"] - max_end)
        worst[k] = max(worst.get(k, -99.0), m)
    try:
        sybr = sybr_multiplex(items, kw, max_dimer, max_end)
    except Exception:                                        # noqa: BLE001
        sybr = None
    return {"genes": genes, "pairs": rows, "n_checked": len(rows), "sybr": sybr,
            "flagged": sum(1 for r in rows if r["flag"]), "max_dimer_tm": max_dimer,
            "max_end_tm": max_end, "profile": profile, "lab": lab,
            "worst": {k: round(v, 1) for k, v in worst.items()},
            "bad_genes": sorted({"|".join(sorted((r["ga"], r["gb"]))) for r in rows if r["flag"]})}


# ── SYBR multiplex: telling products apart by the melt curve ────────────────
# Ririe et al. 1997 told apart products whose Tm differed by < 2 °C (a
# measurement, on a dedicated
# instrument). A predicted Tm is uncertain by some 2–3 °C, so the default
# threshold is
# more cautious.
SYBR_MIN_DTM = 3.0
SYBR_MAX_CAND = 5          # pairs per gene considered during the selection
SYBR_MAX_GENES = 8


def _peaks(p: dict) -> List[float]:
    pk = [float(x["t"]) for x in (p.get("melt_peaks") or []) if x.get("t") is not None]
    if not pk and p.get("melt_tm") is not None:
        pk = [float(p["melt_tm"])]
    return pk


def _cands(d: dict) -> List[dict]:
    pairs = [p for p in (d.get("pairs") or []) if _peaks(p)]
    rec = [p for p in pairs if p.get("recommended")]
    return (rec or pairs[:3])[:SYBR_MAX_CAND]


def _pair_oligos(p: dict) -> List[str]:
    return [p["left_seq"], p["right_seq"]]


def _min_gap(chosen: List[dict]) -> float:
    gap = 99.0
    for i, a in enumerate(chosen):
        for b in chosen[i + 1:]:
            for ta in _peaks(a):
                for tb in _peaks(b):
                    gap = min(gap, abs(ta - tb))
    return gap


def sybr_multiplex(items: List[dict], kw: dict, max_dimer: float, max_end: float,
                   min_dtm: float = SYBR_MIN_DTM) -> Optional[dict]:
    """Choosing the pairs (one per gene) for a SYBR multiplex: the largest
    smallest gap between the predicted melt peaks of the genes, with no dimers
    between genes."""
    genes = []
    for d in items:
        c = _cands(d)
        if c:
            genes.append((d.get("symbol") or d.get("query") or "?", c, d))
    if len(genes) < 2:
        return None
    probes = any(p.get("probe_seq") for _g, c, _d in genes for p in c)
    cur = []
    for g, c, d in genes:
        pairs = d.get("pairs") or []
        p0 = next((x for x in pairs if x.get("recommended")), pairs[0] if pairs else None)
        cur.append(p0 if p0 is not None and _peaks(p0) else c[0])

    def row(g, p):
        return {"gene": g, "rank": p.get("rank"), "tm": round(_peaks(p)[0], 1),
                "peaks": [round(t, 1) for t in _peaks(p)], "size": p.get("product_size"),
                "recommended": bool(p.get("recommended"))}

    out = {"min_dtm": min_dtm, "probes": probes,
           "current": [row(g, p) for (g, _c, _d), p in zip(genes, cur)],
           "current_gap": round(_min_gap(cur), 1), "best": None, "best_gap": None,
           "searched": False}
    if len(genes) > SYBR_MAX_GENES:
        return out
    try:
        import primer3
    except ImportError:
        return out
    het = getattr(primer3, "calc_heterodimer", None) or primer3.bindings.calc_heterodimer
    end = getattr(primer3, "calc_end_stability", None) or primer3.bindings.calc_end_stability
    clash_cache: Dict[tuple, bool] = {}

    def clash(a: dict, b: dict) -> bool:
        k = (id(a), id(b))
        if k not in clash_cache:
            bad = False
            for x in _pair_oligos(a):
                for y in _pair_oligos(b):
                    try:
                        if (het(x, y, **kw).tm > max_dimer or end(x, y, **kw).tm > max_end
                                or end(y, x, **kw).tm > max_end):
                            bad = True
                            break
                    except Exception:                        # noqa: BLE001
                        continue
                if bad:
                    break
            clash_cache[k] = clash_cache[(id(b), id(a))] = bad
        return clash_cache[k]

    best = {"gap": -1.0, "rsum": 1e9, "pick": None}

    def rsum(pick):
        return sum(int(p.get("rank") or 0) for p in pick)

    def search(i: int, pick: List[dict], gap: float) -> None:
        if gap < best["gap"]:
            return                                          # worse than what was found
        if i == len(genes):
            r = rsum(pick)
            if gap > best["gap"] or (gap == best["gap"] and r < best["rsum"]):
                best.update(gap=gap, rsum=r, pick=list(pick))
            return
        for p in genes[i][1]:
            if any(clash(p, q) for q in pick):
                continue
            g2 = min(gap, _min_gap(pick + [p]) if pick else 99.0)
            search(i + 1, pick + [p], g2)

    search(0, [], 99.0)
    out["searched"] = True
    if best["pick"] is not None:
        out["best"] = [row(g, p) for (g, _c, _d), p in zip(genes, best["pick"])]
        out["best_gap"] = round(best["gap"], 1)
    return out


def save(outdir: str, data: Optional[dict]) -> None:
    if data is None:
        return
    try:
        with open(os.path.join(outdir, COMPAT_FILE), "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=1)
    except OSError:
        pass


def load(outdir: str) -> Optional[dict]:
    try:
        with open(os.path.join(outdir, COMPAT_FILE), encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError, TypeError):
        return None


def get(items: List[dict], outdir: Optional[str] = None) -> Optional[dict]:
    """Computes it (when primer3 is there) or reads the stored result from the
    folder."""
    data = compute(items)
    if data is None and outdir:
        data = load(outdir)
    return data
