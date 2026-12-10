# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""
gyracore_primer/assays/oligo.py — the oligonucleotide analyzer (the "Oligo
analyzer" page).

For any sequence (primer, probe): length, GC, Tm in reaction conditions and in
the Primer3 default conditions, hairpin, homodimer, 3′-end dimer, the longest 3′
end pairing, repeats. For a second oligo: the heterodimer and the 3′-end dimers
(a probe has a blocked 3′ end — only a primer on the probe can be extended). The
thermodynamic model is Primer3's (SantaLucia) [3] [4]; the thresholds and rules
are the same as in design (the strict / standard profile), so the result agrees
with how the program judges pairs.

Needs primer3-py (computed where the computation happens: WSL / Linux).
"""

import re
from typing import Dict, List, Optional

MIN_LEN, MAX_LEN = 8, 60
P3_DEFAULT = dict(mv_conc=50.0, dv_conc=1.5, dntp_conc=0.6, dna_conc=50.0)


def clean(seq: str) -> str:
    """Sekwencja z tekstu: bez „5′-”, „-3′”, spacji i cyfr; U → T; wielkie litery."""
    s = re.sub(r"5['′’]?-|-3['′’]?|5['′’]|3['′’]", "", seq or "")
    s = re.sub(r"[\s\d\-_.,;:]", "", s).upper().replace("U", "T")
    return s


def check(seq: str) -> Optional[str]:
    """An error in the sequence (as text), or None."""
    if not seq:
        return "pusta sekwencja"
    bad = sorted(set(seq) - set("ACGT"))
    if bad:
        return "niedozwolone znaki: " + " ".join(bad) + " (tylko A, C, G, T/U)"
    if not MIN_LEN <= len(seq) <= MAX_LEN:
        return f"długość {len(seq)} nt — dozwolone {MIN_LEN}–{MAX_LEN} nt"
    return None


def _struct(res, kind: str) -> List[str]:
    """A structure from Primer3 (ascii) as lines to show in a monospace font.
    A dimer: the top strand 5′→3′, the pairs "|", the bottom strand 3′→5′."""
    lines = [ln.split("\t", 1)[1] if "\t" in ln else ln
             for ln in (getattr(res, "ascii_structure_lines", None) or [])]
    if not lines or not any(x.strip() for x in lines):
        return []
    if kind == "hairpin" and len(lines) >= 2:
        return ["   " + lines[0], "5′ " + lines[1] + " 3′"]
    if len(lines) == 4:
        t1, t2, b2, b1 = lines
        n = max(len(t1), len(t2), len(b2), len(b1))
        t1, t2, b2, b1 = (x.ljust(n) for x in (t1, t2, b2, b1))
        top = "".join(a if a != " " else b for a, b in zip(t1, t2))
        bot = "".join(a if a != " " else b for a, b in zip(b1, b2))
        mid = "".join("|" if a != " " and b != " " else " " for a, b in zip(t2, b2))
        return ["5′ " + top.rstrip() + " 3′", "   " + mid.rstrip(), "3′ " + bot.rstrip() + " 5′"]
    return lines


def analyze(seqs: List[str], kinds: List[str], lab: Dict[str, float],
            profile: str = "restrykcyjny") -> dict:
    """seqs: 1–2 sequences; kinds: "primer" | "probe"; lab: lab_mg, lab_primer_nm,
    lab_dntp, lab_mv. Returns a dict of results (no primer3 objects — JSON-ready)."""
    import primer3
    from gyracore_primer.engine import design as eng
    # the input is checked here as well: analyze() is called by the window, by the
    # command line and by the computing backend, and without this primer3 throws a
    # raw b'Empty first sequence'
    seqs = [clean(x) for x in (seqs or [])]
    if not seqs:
        raise ValueError("podaj co najmniej jedną sekwencję")
    for i, x in enumerate(seqs, 1):
        err = check(x)
        if err:
            raise ValueError(f"sekwencja {i}: {err}" if len(seqs) > 1 else err)
    prof = eng.PROFILES.get(profile, eng.PROFILES["restrykcyjny"])
    base = eng.default_args(profile=profile)
    eng.apply_profile(base)
    wobble = prof["count_wobble"]
    max3 = base.max_3prime_pairs
    th = {"hairpin": prof["max_hairpin_tm"], "dimer": prof["max_dimer_tm"],
          "end": prof["max_end_dimer_tm"], "max3": max3, "poly_x": base.max_poly_x,
          "dinuc": base.max_dinuc_repeats, "tm_diff": base.tm_diff,
          "tm_min": base.tm_min, "tm_max": base.tm_max, "gc_min": 40.0, "gc_max": 60.0,
          "len_min": 18, "len_max": 25, "gc_clamp": base.gc_clamp,
          "max_end_gc": base.max_end_gc}
    kw = dict(mv_conc=float(lab.get("lab_mv", 50.0)), dv_conc=float(lab.get("lab_mg", 3.0)),
              dntp_conc=float(lab.get("lab_dntp", 0.8)),
              dna_conc=float(lab.get("lab_primer_nm", 500.0)))
    # structures as in design: in reaction conditions (strict profile)
    # or in the Primer3 default conditions (standard profile)
    skw = kw if prof["eval_at_lab"] else dict(mv_conc=base.mv, dv_conc=base.dv,
                                              dntp_conc=base.dntp, dna_conc=base.dna_conc)
    out = {"oligos": [], "pair": None, "thresholds": th, "profile": profile, "lab": kw,
           "struct_cond": "lab" if prof["eval_at_lab"] else "primer3"}
    for s, k in zip(seqs, kinds):
        hp = primer3.calc_hairpin(s, output_structure=True, **skw)
        ho = primer3.calc_homodimer(s, output_structure=True, **skw)
        end = primer3.calc_end_stability(s, s, **skw).tm if k != "probe" else 0.0
        mono, di = eng.max_repeat_units(s)
        gc = 100.0 * sum(c in "GC" for c in s) / len(s)
        o = {"seq": s, "kind": k, "len": len(s), "gc": round(gc, 1),
             "gc_end5": sum(c in "GC" for c in s[-5:]),
             "tm_lab": round(primer3.calc_tm(s, **kw), 1),
             "tm_p3": round(primer3.calc_tm(s, **P3_DEFAULT), 1),
             "hairpin_tm": round(max(0.0, hp.tm), 1), "hairpin_dg": round(hp.dg / 1000, 2),
             "hairpin_struct": _struct(hp, "hairpin") if hp.structure_found else [],
             "homodimer_tm": round(max(0.0, ho.tm), 1), "homodimer_dg": round(ho.dg / 1000, 2),
             "homodimer_struct": _struct(ho, "dimer") if ho.structure_found else [],
             "end_dimer_tm": round(max(0.0, end), 1),
             "run3": eng.three_prime_complement_run(s, s, wobble) if k != "probe" else 0,
             "poly_x": mono, "dinuc": di}
        issues = []
        if o["hairpin_tm"] > th["hairpin"]:
            issues.append(f"spinka {o['hairpin_tm']:.0f} °C (> {th['hairpin']:.0f} °C)")
        if o["homodimer_tm"] > th["dimer"]:
            issues.append(f"homodimer {o['homodimer_tm']:.0f} °C (> {th['dimer']:.0f} °C)")
        if o["end_dimer_tm"] > th["end"]:
            issues.append(f"dimer końca 3′ {o['end_dimer_tm']:.0f} °C (> {th['end']:.0f} °C)")
        if o["run3"] > max3:
            issues.append(f"parowanie końca 3′ {o['run3']} nt (> {max3})")
        if mono > th["poly_x"]:
            issues.append(f"poly-X {mono} (> {th['poly_x']})")
        if di > th["dinuc"]:
            issues.append(f"powtórzenie dinukleotydu ×{di} (> {th['dinuc']})")
        o["issues"] = issues
        # the program's primer design rules (Primer3: length, GC, Tm in the conditions
        # Primer3, koniec 3′) — informacyjnie; sonda ma inne zasady
        rules = []
        if k == "primer":
            if not th["len_min"] <= o["len"] <= th["len_max"]:
                rules.append(f"długość {o['len']} nt (program: {th['len_min']}–{th['len_max']})")
            if not th["gc_min"] <= gc <= th["gc_max"]:
                rules.append(f"GC {gc:.0f} % (program: {th['gc_min']:.0f}–{th['gc_max']:.0f} %)")
            if not th["tm_min"] <= o["tm_p3"] <= th["tm_max"]:
                rules.append(f"Tm {o['tm_p3']:.1f} °C (program: {th['tm_min']:.0f}–"
                             f"{th['tm_max']:.0f} °C, warunki Primer3)")
            clamp = len(s) - len(s.rstrip("GC"))
            if clamp < th["gc_clamp"]:
                rules.append(f"brak G/C na końcu 3′ (program: ≥ {th['gc_clamp']})")
            if o["gc_end5"] > th["max_end_gc"]:
                rules.append(f"G/C w 5 ostatnich nt: {o['gc_end5']} (program: ≤ "
                             f"{th['max_end_gc']})")
        o["rules"] = rules
        out["oligos"].append(o)
    if len(seqs) == 2:
        a, b = seqs
        ka, kb = kinds
        he = primer3.calc_heterodimer(a, b, output_structure=True, **skw)
        ends = {}
        if ka != "probe":
            ends["1→2"] = primer3.calc_end_stability(a, b, **skw).tm
        if kb != "probe":
            ends["2→1"] = primer3.calc_end_stability(b, a, **skw).tm
        worst = max(ends, key=ends.get) if ends else ""
        run = 0
        if ka != "probe" and kb != "probe":
            run = eng.three_prime_complement_run(a, b, wobble)
        pr = {"het_tm": round(max(0.0, he.tm), 1), "het_dg": round(he.dg / 1000, 2),
              "het_struct": _struct(he, "dimer") if he.structure_found else [],
              "end_tm": round(max(0.0, ends.get(worst, 0.0)), 1), "end_dir": worst,
              "run3": run,
              "dtm": round(abs(out["oligos"][0]["tm_p3"] - out["oligos"][1]["tm_p3"]), 1)}
        issues = []
        if pr["het_tm"] > th["dimer"]:
            issues.append(f"heterodimer {pr['het_tm']:.0f} °C (> {th['dimer']:.0f} °C)")
        if pr["end_tm"] > th["end"]:
            issues.append(f"dimer końca 3′ {worst} {pr['end_tm']:.0f} °C "
                          f"(> {th['end']:.0f} °C)")
        if run > max3:
            issues.append(f"parowanie końców 3′ {run} nt (> {max3})")
        if (ka == kb == "primer" and th["tm_diff"] is not None
                and pr["dtm"] > float(th["tm_diff"])):
            issues.append(f"różnica Tm {pr['dtm']:.1f} °C (> {float(th['tm_diff']):.0f} °C)")
        pr["issues"] = issues
        out["pair"] = pr
    return out
