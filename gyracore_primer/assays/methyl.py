# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""
gyracore_primer/assays/methyl.py — DNA methylation: primers for bisulfite-
converted DNA.

Bisulfite turns UNmethylated cytosines into uracil (read as T in PCR) and leaves
5-methylcytosines alone [57, 58]. After conversion the two strands are no longer
complementary, so primers are designed separately for the top and the bottom
strand.

The assays:
  BSP      sequencing after conversion: primers WITHOUT CpG, so they amplify the
           methylated and the unmethylated template alike; the methylation is
           read from the sequence of the product [58, 59];
  MSP      two primer pairs: one matches the methylated template, the other the
           unmethylated one; the primers contain CpG, preferably near the 3′ end
           [57];
  MS-HRM   one CpG-free primer pair (as in BSP) and a short amplicon; the
           product from the methylated and from the unmethylated template has a
           clearly different melt curve, and the methylation level is judged by
           comparison with standards of known M:U ratio [60].

The program also computes the predicted Tm difference of the products (a
Poland–Scheraga model, engine/melt.py) and shows how many CpGs the amplicon
covers.
"""

import re
from typing import Dict, List, Optional, Tuple

# ── parameters (the program's defaults; they can be changed in the window) ──
CGI_WIN = 200                      # nt okna przy szukaniu wysp CpG
CGI_GC = 50.0                      # % G+C
CGI_OE = 0.6                       # obserwowane / oczekiwane CpG
BSP_LEN = (20, 30)                 # nt — DNA po konwersji jest ubogie w GC
BSP_TM = (50.0, 62.0)              # °C
MSP_LEN = (18, 30)
MSP_TM = (50.0, 65.0)
TM_OPT = 57.0
GC_RANGE = (20.0, 65.0)            # % GC startera po konwersji
STRUCT_MAX = 50.0                  # °C — spinka / homodimer
BSP_AMP = (150, 500)               # bp
MSP_AMP = (80, 250)                # bp
HRM_AMP = (80, 160)                # bp
MIN_CONV_C = 2                     # how many converted Cs a BSP primer must hold
MIN_CPG_AMP = 2                    # how many CpGs the amplicon should cover


def revcomp(s: str) -> str:
    return s.translate(str.maketrans("ACGTacgtNn", "TGCAtgcaNn"))[::-1]


def clean(s: str) -> str:
    return "".join(c for c in (s or "").upper() if c.isalpha()).replace("U", "T")


# ── konwersja wodorosiarczynem ──────────────────────────────────────────────
def convert(seq: str, methylated: bool = False, strand: str = "top") -> str:
    """The converted sequence. strand "top" — the strand given, "bottom" — the
    opposite one (first the reverse complement, then the conversion)."""
    s = clean(seq)
    if strand == "bottom":
        s = revcomp(s)
    out = []
    for i, c in enumerate(s):
        if c != "C":
            out.append(c)
        elif i + 1 < len(s) and s[i + 1] == "G":          # cytozyna w CpG
            out.append("C" if methylated else "T")
        else:
            out.append("T")                                # poza CpG zawsze T
    return "".join(out)


def cpg_positions(seq: str) -> List[int]:
    """Pozycje (0-based) cytozyn w dinukleotydach CpG."""
    return [m.start() for m in re.finditer("(?=CG)", clean(seq))]


def _window_ok(w: str, gc_min: float, oe_min: float) -> bool:
    g, c = w.count("G"), w.count("C")
    cg = w.count("CG")
    gc = 100.0 * (g + c) / len(w)
    oe = (cg * len(w) / (c * g)) if c and g else 0.0
    return gc >= gc_min and oe >= oe_min


def cpg_islands(seq: str, win: int = CGI_WIN, gc_min: float = CGI_GC,
                oe_min: float = CGI_OE) -> List[dict]:
    """Stretches with a high G+C content and a high CpG frequency [61].
    The thresholds are a program setting, not a standard — they can be changed."""
    s = clean(seq)
    if len(s) < win:
        return []
    hits = []
    for i in range(0, len(s) - win + 1, 10):
        w = s[i:i + win]
        g, c = w.count("G"), w.count("C")
        cg = w.count("CG")
        gc = 100.0 * (g + c) / win
        oe = (cg * win / (c * g)) if c and g else 0.0
        if gc >= gc_min and oe >= oe_min:
            if hits and i <= hits[-1]["end"]:
                hits[-1]["end"] = i + win
                hits[-1]["gc"] = max(hits[-1]["gc"], round(gc, 1))
                hits[-1]["oe"] = max(hits[-1]["oe"], round(oe, 2))
            else:
                hits.append({"start": i, "end": i + win, "gc": round(gc, 1),
                             "oe": round(oe, 2)})
    # the window edges are approximate — we trim them with a shorter window (100 nt)
    for h in hits:
        for _ in range(60):
            w = s[h["start"]:h["start"] + 100]
            if len(w) < 100 or _window_ok(w, gc_min, oe_min):
                break
            h["start"] += 10
        for _ in range(60):
            w = s[max(0, h["end"] - 100):h["end"]]
            if len(w) < 100 or _window_ok(w, gc_min, oe_min):
                break
            h["end"] -= 10
    hits = [h for h in hits if h["end"] - h["start"] >= win // 2]
    for h in hits:
        w = s[h["start"]:h["end"]]
        g, c = w.count("G"), w.count("C")
        h["cpg"] = w.count("CG")
        h["len"] = h["end"] - h["start"]
        h["gc"] = round(100.0 * (g + c) / max(1, h["len"]), 1)
        h["oe"] = round((h["cpg"] * h["len"] / (c * g)) if c and g else 0.0, 2)
    return hits


# ── termodynamika ───────────────────────────────────────────────────────────
def _kw(lab: Dict[str, float]) -> dict:
    return dict(mv_conc=float(lab.get("lab_mv", 50.0)), dv_conc=float(lab.get("lab_mg", 3.0)),
                dntp_conc=float(lab.get("lab_dntp", 0.8)),
                dna_conc=float(lab.get("lab_primer_nm", 500.0)))


def _tm(seq: str, lab: Dict[str, float]) -> float:
    import primer3
    return round(primer3.calc_tm(seq, **_kw(lab)), 1)


def _struct(seq: str, lab: Dict[str, float]) -> Tuple[float, float]:
    import primer3
    return (round(primer3.calc_hairpin(seq, **_kw(lab)).tm, 1),
            round(primer3.calc_homodimer(seq, **_kw(lab)).tm, 1))


def _end_stab(primer: str, template: str, lab: Dict[str, float]) -> float:
    """The stability of the primer's 3′ end on the template — this is how we
    measure the difference between the methylated and the unmethylated template
    (as with SNP alleles)."""
    import primer3
    return round(max(0.0, primer3.calc_end_stability(primer, template, **_kw(lab)).tm), 1)


def _gc(s: str) -> float:
    return 100.0 * sum(c in "GC" for c in s) / max(1, len(s))


def _runs(s: str) -> int:
    best = run = 1
    for i in range(1, len(s)):
        run = run + 1 if s[i] == s[i - 1] else 1
        best = max(best, run)
    return best


def _ok(seq: str, lab: Dict[str, float], tm_rng, struct_max: float = STRUCT_MAX) -> Optional[dict]:
    tm = _tm(seq, lab)
    gc = _gc(seq)
    if not (tm_rng[0] <= tm <= tm_rng[1]) or not (GC_RANGE[0] <= gc <= GC_RANGE[1]):
        return None
    if _runs(seq) > 6:                      # converted DNA has long runs of T
        return None
    hp, hd = _struct(seq, lab)
    if max(hp, hd) > struct_max:
        return None
    return {"seq": seq, "len": len(seq), "tm": tm, "gc": round(gc, 1),
            "hairpin": hp, "homodimer": hd}


# ── BSP primers (CpG-free) ─────────────────────────────────────────────────
def _conv_c_count(orig: str, lo: int, hi: int) -> int:
    """How many cytosines outside CpG (i.e. converted to T) lie in the stretch —
    these are the control of complete conversion [58, 59]."""
    s = orig[lo:hi]
    return sum(1 for i, c in enumerate(s)
               if c == "C" and not (i + 1 < len(s) and s[i + 1] == "G"))


def _pick_bsp(orig: str, conv: str, lo: int, hi: int, strand: str, lab: Dict[str, float],
              lens=BSP_LEN, tm_rng=BSP_TM, need_c: int = MIN_CONV_C) -> Optional[dict]:
    """A BSP primer: CpG-free, with at least `need_c` converted cytosines, one of
    them within the last 5 nt of the 3′ end (the conversion control)."""
    best = None
    for n in range(lens[0], lens[1] + 1):
        for s0 in range(max(0, lo), min(len(conv), hi) - n + 1):
            if "CG" in orig[s0:s0 + n]:                 # CpG w starterze — odpada
                continue
            nc = _conv_c_count(orig, s0, s0 + n)
            if nc < need_c:
                continue
            site = conv[s0:s0 + n]
            seq = site if strand == "+" else revcomp(site)
            end5 = _conv_c_count(orig, s0 + n - 5, s0 + n) if strand == "+" \
                else _conv_c_count(orig, s0, s0 + 5)
            p = _ok(seq, lab, tm_rng)
            if p is None:
                continue
            p.update(start=s0, end=s0 + n, strand=strand, conv_c=nc, conv_c_end=end5,
                     score=abs(p["tm"] - TM_OPT) + (0.0 if end5 else 1.5)
                     + max(0, 3 - nc) * 0.5)
            if best is None or p["score"] < best["score"]:
                best = p
    return best


def _bsp_cands(orig: str, conv: str, lo: int, hi: int, strand: str, lab: Dict[str, float],
               lens, tm_rng, need_c: int, step: int = 2) -> List[dict]:
    """BSP candidates on a given strand — computed ONCE for the whole stretch
    (the program used to compute them separately for every product length,
    which took minutes)."""
    out: List[dict] = []
    lo, hi = max(0, lo), min(len(conv), hi)
    for s0 in range(lo, hi - lens[0] + 1, step):
        best = None
        for n in range(lens[0], lens[1] + 1):
            if s0 + n > hi:
                break
            if "CG" in orig[s0:s0 + n]:
                continue
            nc = _conv_c_count(orig, s0, s0 + n)
            if nc < need_c:
                continue
            site = conv[s0:s0 + n]
            seq = site if strand == "+" else revcomp(site)
            tm = _tm(seq, lab)
            if tm > tm_rng[1]:
                break                      # a longer primer will have an even higher Tm
            if tm < tm_rng[0]:
                continue
            p = _ok(seq, lab, tm_rng)
            if p is None:
                continue
            end5 = (_conv_c_count(orig, s0 + n - 5, s0 + n) if strand == "+"
                    else _conv_c_count(orig, s0, s0 + 5))
            p.update(start=s0, end=s0 + n, strand=strand, conv_c=nc, conv_c_end=end5,
                     score=abs(p["tm"] - TM_OPT) + (0.0 if end5 else 1.5)
                     + max(0, 3 - nc) * 0.5)
            if best is None or p["score"] < best["score"]:
                best = p
        if best:
            out.append(best)
    return out


def _pair_bsp(orig: str, conv: str, lab: Dict[str, float], amp: Tuple[int, int],
              region: Tuple[int, int], lens=BSP_LEN, tm_rng=BSP_TM,
              need_c: int = MIN_CONV_C) -> Optional[dict]:
    lo, hi = max(0, region[0] - 300), min(len(conv), region[1] + 300)
    fs = _bsp_cands(orig, conv, lo, hi, "+", lab, lens, tm_rng, need_c)
    rs = _bsp_cands(orig, conv, lo, hi, "-", lab, lens, tm_rng, need_c)
    best = None
    for f in fs:
        for r in rs:
            real = r["end"] - f["start"]
            if real < amp[0]:
                continue
            if real > amp[1]:
                break                       # the R candidates are sorted by position
            n_cpg = len(cpg_positions(orig[f["end"]:r["start"]]))
            score = (f["score"] + r["score"] + abs(f["tm"] - r["tm"])
                     - min(n_cpg, 12) * 0.4)
            if best is None or score < best["score_all"]:
                best = {"F": f, "R": r, "product": real, "cpg": n_cpg, "score_all": score}
    return best


# ── oznaczenia ──────────────────────────────────────────────────────────────
def design_bsp(seq: str, lab: Dict[str, float], amp: Tuple[int, int] = BSP_AMP,
               region: Optional[Tuple[int, int]] = None, strand: str = "top") -> dict:
    """BSP: CpG-free primers — they amplify both templates alike [58, 59]."""
    orig = clean(seq) if strand == "top" else revcomp(clean(seq))
    conv = convert(orig, methylated=False, strand="top")
    reg = region or (0, len(orig))
    best = None
    for lens, tm_rng, need_c, why in ((BSP_LEN, BSP_TM, MIN_CONV_C, ""),
                                      ((20, 32), (48.0, 64.0), MIN_CONV_C,
                                       "poszerzone kryteria (20–32 nt, Tm 48–64 °C) — DNA po "
                                       "konwersji jest ubogie w GC"),
                                      ((20, 32), (46.0, 66.0), 1,
                                       "poszerzone kryteria; starter ma tylko jedną zamienioną "
                                       "cytozynę — słabsza kontrola pełnej konwersji [58]")):
        best = _pair_bsp(orig, conv, lab, amp, reg, lens, tm_rng, need_c)
        if best:
            best["relaxed"] = why
            break
    if not best:
        raise ValueError(f"nie znalazłam pary BSP ({amp[0]}–{amp[1]} bp) bez CpG w starterach — "
                         "podaj dłuższą sekwencję albo zmień zakres amplikonu")
    notes: List[str] = []
    if best.get("relaxed"):
        notes.append(best["relaxed"])
    if best["cpg"] < MIN_CPG_AMP:
        notes.append(f"amplikon obejmuje tylko {best['cpg']} CpG — przesuń region albo wydłuż "
                     "amplikon, żeby odczyt metylacji miał sens")
    for k in ("F", "R"):
        if not best[k]["conv_c_end"]:
            notes.append(f"starter {k}: w ostatnich 5 nt końca 3′ nie ma zamienionej cytozyny — "
                         "słabsza kontrola pełnej konwersji (DNA niezkonwertowane może się "
                         "namnożyć) [58, 59]")
    notes.append("startery nie zawierają CpG, więc amplifikują matrycę zmetylowaną "
                 "i niezmetylowaną tak samo — metylację odczytuje się dopiero z sekwencji "
                 "produktu [58]")
    return {"kind": "BSP", "F": best["F"], "R": best["R"], "product": best["product"],
            "cpg": best["cpg"], "strand": strand, "notes": notes}


def design_mshrm(seq: str, lab: Dict[str, float], amp: Tuple[int, int] = HRM_AMP,
                 region: Optional[Tuple[int, int]] = None, strand: str = "top") -> dict:
    """MS-HRM: a pair as in BSP, a short amplicon; the difference between the melt
    curves of the product from the methylated and the unmethylated template
    [60]."""
    from gyracore_primer.engine import melt
    res = design_bsp(seq, lab, amp, region, strand)
    orig = clean(seq) if strand == "top" else revcomp(clean(seq))
    lo, hi = res["F"]["start"], res["R"]["end"]
    amp_u = convert(orig, methylated=False)[lo:hi]
    amp_m = convert(orig, methylated=True)[lo:hi]
    mv, mg, dn = (float(lab.get("lab_mv", 50.0)), float(lab.get("lab_mg", 3.0)),
                  float(lab.get("lab_dntp", 0.8)))
    s_u = melt.summary(amp_u, mv, mg, dn) or {}
    s_m = melt.summary(amp_m, mv, mg, dn) or {}
    tm_u, tm_m = s_u.get("tm"), s_m.get("tm")
    dtm = None if tm_u is None or tm_m is None else round(tm_m - tm_u, 2)
    notes = [n for n in res["notes"] if "odczytuje się dopiero" not in n]
    if dtm is not None and dtm < 1.0:
        notes.append(f"przewidywana różnica Tm produktów {dtm:.2f} °C — mała; wydłuż amplikon "
                     "albo przesuń go tak, by obejmował więcej CpG [60]")
    notes.append("poziom metylacji ocenia się przez porównanie krzywej próbki z krzywymi "
                 "wzorców o znanym stosunku DNA zmetylowanego do niezmetylowanego (np. 0, 1, "
                 "10, 50, 100 %) [60]")
    notes.append("HRM wymaga barwnika nasycającego i aparatu o wysokiej rozdzielczości "
                 "topnienia [55, 60]")
    return {"kind": "MS-HRM", "F": res["F"], "R": res["R"], "product": res["product"],
            "cpg": res["cpg"], "strand": strand, "tm": {"M": tm_m, "U": tm_u}, "dtm": dtm,
            "notes": notes}


def _msp_cands(orig: str, lo: int, hi: int, strand: str, meth: bool, lab: Dict[str, float],
               lens=MSP_LEN, tm_rng=MSP_TM, struct_max: float = STRUCT_MAX,
               step: int = 2) -> List[dict]:
    """MSP candidates (primers with CpG) on a given strand — computed once for the
    stretch. Template discrimination is measured by the stability of the 3′ end
    on both templates [57]."""
    conv_m = convert(orig, methylated=True)
    conv_u = convert(orig, methylated=False)
    own, other = (conv_m, conv_u) if meth else (conv_u, conv_m)
    out: List[dict] = []
    lo, hi = max(0, lo), min(len(orig), hi)
    for s0 in range(lo, hi - lens[0] + 1, step):
        best = None
        for n in range(lens[0], lens[1] + 1):
            if s0 + n > hi:
                break
            win = orig[s0:s0 + n]
            n_cpg = win.count("CG")
            if not n_cpg:
                continue
            site = own[s0:s0 + n]
            seq = site if strand == "+" else revcomp(site)
            tm = _tm(seq, lab)
            if tm > tm_rng[1]:
                break
            if tm < tm_rng[0]:
                continue
            p = _ok(seq, lab, tm_rng, struct_max)
            if p is None:
                continue
            end_cpg = ("CG" in win[-3:]) if strand == "+" else ("CG" in win[:3])
            t_own = site if strand == "+" else revcomp(site)
            o_site = other[s0:s0 + n]
            t_oth = o_site if strand == "+" else revcomp(o_site)
            e_own = _end_stab(seq, revcomp(t_own), lab)
            e_oth = _end_stab(seq, revcomp(t_oth), lab)
            if e_own < 40.0:
                continue
            p.update(start=s0, end=s0 + n, strand=strand, cpg=n_cpg, cpg_end=bool(end_cpg),
                     end_match=e_own, end_other=e_oth, dtm=round(e_own - e_oth, 1),
                     score=-(e_own - e_oth) * 2.0 + abs(p["tm"] - TM_OPT)
                     + (0.0 if end_cpg else 2.0) - min(n_cpg, 3) * 0.5)
            if best is None or p["score"] < best["score"]:
                best = p
        if best:
            out.append(best)
    return out


def design_msp(seq: str, lab: Dict[str, float], amp: Tuple[int, int] = MSP_AMP,
               region: Optional[Tuple[int, int]] = None, strand: str = "top") -> dict:
    """MSP: a separate primer pair for the methylated and the unmethylated
    template [57]."""
    orig = clean(seq) if strand == "top" else revcomp(clean(seq))
    reg = region or (0, len(orig))
    out: Dict[str, dict] = {}
    notes: List[str] = []
    for key, meth in (("M", True), ("U", False)):
        pair = None
        # the U pair has to cover the same CpGs as M — we look for it in the same place
        want = out.get("M")
        tries = (((25, STRUCT_MAX), (25, STRUCT_MAX + 8), (60, STRUCT_MAX + 8),
                  (None, STRUCT_MAX + 8)) if want
                 else ((None, STRUCT_MAX), (None, STRUCT_MAX + 8)))
        for slack, struct_max in tries:
            if pair:
                break
            tied = want is not None and slack is not None
            lo_lim = max(0, want["F"]["start"] - slack if tied else reg[0] - 200)
            hi_lim = min(len(orig), want["R"]["end"] + slack if tied else reg[1] + 200)
            fs = _msp_cands(orig, lo_lim, hi_lim, "+", meth, lab, struct_max=struct_max)
            rs = _msp_cands(orig, lo_lim, hi_lim, "-", meth, lab, struct_max=struct_max)
            for f in fs:
                for r in rs:
                    real = r["end"] - f["start"]
                    if real < amp[0]:
                        continue
                    if real > amp[1]:
                        break
                    if tied and not (want["R"]["end"] - slack <= r["end"]
                                     <= want["R"]["end"] + slack):
                        continue
                    sc = f["score"] + r["score"] + abs(f["tm"] - r["tm"])
                    if want:                     # a product length similar to the M pair
                        sc += abs(real - want["product"]) / 10.0
                    if pair is None or sc < pair["score"]:
                        pair = {"F": f, "R": r, "product": real, "score": sc,
                                "cpg": len(cpg_positions(orig[f["start"]:r["end"]]))}
        if pair is None:
            raise ValueError("nie znalazłam pary MSP dla matrycy "
                             + ("zmetylowanej" if meth else "niezmetylowanej")
                             + f" ({amp[0]}–{amp[1]} bp) — w tym odcinku brakuje CpG "
                               "w miejscach wiązania; podaj dłuższą sekwencję albo zmień zakres")
        out[key] = pair
    for key in ("M", "U"):
        for k in ("F", "R"):
            p = out[key][k]
            if not p["cpg_end"]:
                notes.append(f"para {key}, starter {k}: CpG nie leży w ostatnich 3 nt końca 3′ — "
                             "różnicowanie matryc będzie słabsze [57]")
            if p["dtm"] < 3.0:
                notes.append(f"para {key}, starter {k}: trwałość końca 3′ różni się między "
                             f"matrycami tylko o {p['dtm']:.1f} °C — dobierz temperaturę "
                             "przyłączania doświadczalnie")
    notes.append("MSP wymaga kontroli: DNA w pełni zmetylowane, DNA niezmetylowane (np. po "
                 "amplifikacji całego genomu) i kontrola bez matrycy; obie pary trzeba sprawdzić "
                 "na tych wzorcach [57]")
    notes.append("startery MSP pasują tylko do DNA po konwersji — na DNA niezkonwertowanym "
                 "nie dają produktu; brak produktu w obu parach oznacza nieudaną konwersję [57]")
    return {"kind": "MSP", "pairs": out, "strand": strand, "notes": notes}


def _preview(work: str, span: int = 54) -> Dict[str, str]:
    cg = cpg_positions(work)
    lo = max(0, (cg[0] - 8) if cg else 0)
    return {"M": convert(work, True)[lo:lo + span],
            "U": convert(work, False)[lo:lo + span], "from": lo + 1}


def design(seq: str, lab: Dict[str, float], kinds: Optional[List[str]] = None,
           name: str = "", strand: str = "top", region: Optional[Tuple[int, int]] = None,
           **kw) -> dict:
    """All the chosen assays for one stretch of DNA (the GENOMIC sequence, before
    conversion)."""
    orig = clean(seq)
    if len(orig) < 120:
        raise ValueError("sekwencja ma mniej niż 120 nt — podaj dłuższy odcinek (promotor, "
                         "wyspa CpG)")
    kinds = kinds or ["bsp", "msp"]
    work = orig if strand == "top" else revcomp(orig)
    out = {"name": name, "length": len(orig), "strand": strand,
           "cpg": len(cpg_positions(work)), "islands": cpg_islands(work),
           # a preview of the conversion from the first CpG — that is where M/U differ
           "converted": _preview(work),
           "assays": {}, "errors": {}}
    fns = {"bsp": design_bsp, "msp": design_msp, "mshrm": design_mshrm}
    amps = {"bsp": kw.get("bsp_amp"), "msp": kw.get("msp_amp"), "mshrm": kw.get("hrm_amp")}
    for k in kinds:
        fn = fns.get(k)
        if fn is None:
            continue
        try:
            kwargs = {"region": region, "strand": strand}
            if amps.get(k):
                kwargs["amp"] = tuple(amps[k])
            out["assays"][k] = fn(seq, lab, **kwargs)
        except ValueError as e:
            out["errors"][k] = str(e)
    return out


def run(text: str, lab: Dict[str, float], opts: Optional[dict] = None) -> dict:
    """Input from the program window: a pasted genomic sequence (before
    conversion)."""
    o = dict(opts or {})
    name = ""
    raw = (text or "").strip()
    if raw.startswith(">"):
        head, _, rest = raw.partition("\n")
        name = head[1:].strip().split()[0] if head[1:].strip() else ""
        raw = rest
    return design(raw, lab, name=name, **o)


REFERENCES = [
    ("[57]", "Herman JG, Graff JR, Myöhänen S, Nelkin BD, Baylin SB. Methylation-specific PCR: "
             "a novel PCR assay for methylation status of CpG islands. Proc Natl Acad Sci USA "
             "1996;93(18):9821–9826."),
    ("[58]", "Clark SJ, Harrison J, Paul CL, Frommer M. High sensitivity mapping of methylated "
             "cytosines. Nucleic Acids Res 1994;22(15):2990–2997."),
    ("[59]", "Li LC, Dahiya R. MethPrimer: designing primers for methylation PCRs. "
             "Bioinformatics 2002;18(11):1427–1431."),
    ("[60]", "Wojdacz TK, Dobrovic A. Methylation-sensitive high resolution melting (MS-HRM): "
             "a new approach for sensitive and high-throughput assessment of methylation. "
             "Nucleic Acids Res 2007;35(6):e41."),
    ("[61]", "Gardiner-Garden M, Frommer M. CpG islands in vertebrate genomes. J Mol Biol "
             "1987;196(2):261–282."),
]
