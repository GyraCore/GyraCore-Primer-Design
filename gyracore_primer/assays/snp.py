# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""
gyracore_primer/assays/snp.py — SNP genotyping: allele-specific primers (ARMS)
and HRM.

Three assay types for one variant:

  ARMS            two reactions: a separate primer for each allele (its 3′ end
                  on the SNP) + a common primer from the other side [52];
  tetra-ARMS      one reaction: two outer primers (the control band) and two
                  inner allele-specific ones, products of different lengths
                  resolved on a gel [53];
  HRM             a short amplicon with the SNP in the middle; the genotype from
                  the melt curve (the heterozygote from the curve shape, the
                  homozygotes from the Tm) [55].

An allele-specific primer carries a deliberate second mismatch near its 3′ end —
a terminal mismatch alone does not always block extension [52, 54]. The program
tries every variant (positions 2 and 3 from the 3′ end, three bases) and picks
the one that separates the alleles most strongly: it computes the Tm of the
duplex of the primer with the template of each allele (the Primer3 / SantaLucia
model).

For HRM the program computes the predicted melt curve of both homozygotes (a
Poland–Scheraga model, engine/melt.py) and gives the Tm difference. Changes
between the A::T and G::C pairs (about 84 % of human SNPs) give a difference of
0.8–1.4 °C; changes that keep the base pair (C/G, A/T) give < 0.4 °C, and when
the nearest neighbours are symmetric the homozygotes cannot be told apart — then
15 % of a known homozygote is added to the sample [55].
"""

import re
from typing import Dict, List, Optional, Tuple

AS_LEN = (18, 30)                  # nt startera allelospecyficznego
AS_WIDE = (15, 30)                 # krok awaryjny: odcinki bogate/ubogie w GC
COM_LEN = (18, 27)                 # nt of the common / outer primer
TM_TARGET = 60.0
TM_RANGE = (56.0, 65.0)
TM_WIDE = (52.0, 65.0)             # starter allelospecyficzny (koniec 3′ na SNP)
TM_WIDER = (52.0, 70.0)            # krok awaryjny
GC_RANGE = (30.0, 70.0)
GC_WIDE = (20.0, 80.0)             # the fallback step — the Primer3 default range [3]
MM_POS = (2, 3)                    # the position of the deliberate mismatch from the 3′ end
HRM_AMP = (50, 120)                # bp amplikonu do HRM [55]
ARMS_AMP = (90, 400)               # bp produktu allelospecyficznego
STRUCT_MAX = 45.0                  # °C — spinka / homodimer startera
END_MIN = 45.0                     # °C — the lowest 3′-end stability on its own allele

_IUPAC = {"R": "AG", "Y": "CT", "S": "CG", "W": "AT", "K": "GT", "M": "AC"}
# klasy SNP wg zmiany pary zasad [55]
_CLASS = {frozenset("CT"): 1, frozenset("AG"): 1,      # A::T <-> G::C
          frozenset("AC"): 2, frozenset("GT"): 2,      # A::T <-> G::C
          frozenset("CG"): 3, frozenset("AT"): 4}      # para zasad zachowana


def revcomp(s: str) -> str:
    return s.translate(str.maketrans("ACGTacgtNn", "TGCAtgcaNn"))[::-1]


def clean(s: str) -> str:
    return "".join(c for c in (s or "").upper() if c.isalpha()).replace("U", "T")


def parse_marked(text: str) -> Tuple[str, int, Tuple[str, str], str]:
    """A sequence with the SNP marked: "ACGT[A/G]TTCA" or an IUPAC code
    ("...R..."). Returns (sequence with allele 1, 0-based position, (allele1,
    allele2), name)."""
    raw = (text or "").strip()
    name = ""
    if raw.startswith(">"):
        head, _, rest = raw.partition("\n")
        name = head[1:].strip().split()[0] if head[1:].strip() else ""
        raw = rest
    m = re.search(r"\[\s*([ACGTacgt])\s*/\s*([ACGTacgt])\s*\]", raw)
    if m:
        a1, a2 = m.group(1).upper(), m.group(2).upper()
        before = clean(raw[:m.start()])
        after = clean(raw[m.end():])
        return before + a1 + after, len(before), (a1, a2), name
    # the bracket is there but the alleles cannot be read — without this "[X/Y]"
    # would pass through and the letter Y (the IUPAC code C/T) would be taken for
    # a SNP somewhere else
    bad = re.search(r"\[[^\]]{0,12}\]", raw)
    if bad:
        raise ValueError(f"nie rozumiem zaznaczenia {bad.group(0)} — allele podaj jako "
                         "[A/G] (tylko A, C, G, T)")
    seq = clean(raw)
    hits = [(i, c) for i, c in enumerate(seq) if c in _IUPAC]
    if len(hits) == 1:
        i, c = hits[0]
        a1, a2 = _IUPAC[c][0], _IUPAC[c][1]
        return seq[:i] + a1 + seq[i + 1:], i, (a1, a2), name
    if len(hits) > 1:
        raise ValueError("w sekwencji jest kilka miejsc zmiennych — zostaw jedno "
                         "(np. [A/G]) albo jeden kod IUPAC")
    raise ValueError("nie znalazłam SNP w sekwencji — zaznacz go jako [A/G] albo kodem "
                     "IUPAC (R, Y, S, W, K, M)")


def snp_class(alleles: Tuple[str, str]) -> int:
    """The SNP class by the base-pair change [55]: 1, 2 — the pair changes (easy
    HRM); 3 (C/G), 4 (A/T) — the pair is kept, the Tm difference is < 0.4 °C."""
    return _CLASS.get(frozenset(alleles), 0)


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


def end_stability(primer: str, template: str, lab: Dict[str, float]) -> float:
    """The stability of the primer's 3′ END on the template (°C) — this is what
    decides extension, so this is how we measure the difference between the
    alleles. calc_heterodimer is no good for it: it looks for the best duplex
    anywhere, so a mismatch at the 3′ end barely changes the result (checked:
    62.9 → 62.1 °C, while the end stability falls 62.9 → 53.2 °C)."""
    import primer3
    return round(primer3.calc_end_stability(primer, template, **_kw(lab)).tm, 1)


def _gc(s: str) -> float:
    return 100.0 * sum(c in "GC" for c in s) / max(1, len(s))


def _runs(seq: str) -> int:
    best = run = 1
    for i in range(1, len(seq)):
        run = run + 1 if seq[i] == seq[i - 1] else 1
        best = max(best, run)
    return best


def _ok_primer(seq: str, lab: Dict[str, float], tm_range=TM_RANGE,
               struct_max: float = STRUCT_MAX, gc_range=GC_RANGE) -> Optional[dict]:
    tm = _tm(seq, lab)
    gc = _gc(seq)
    if not (tm_range[0] <= tm <= tm_range[1]) or not (gc_range[0] <= gc <= gc_range[1]):
        return None
    if _runs(seq) > 4:
        return None
    hp, hd = _struct(seq, lab)
    if max(hp, hd) > struct_max:
        return None
    return {"seq": seq, "len": len(seq), "tm": tm, "gc": round(gc, 1),
            "hairpin": hp, "homodimer": hd}


def _pick_common(seq: str, lo: int, hi: int, strand: str, lab: Dict[str, float],
                 lens: Tuple[int, int] = COM_LEN,
                 tm_rng: Tuple[float, float] = TM_RANGE) -> Optional[dict]:
    """The common/outer primer from the window [lo, hi) of the sense sequence.
    When nothing fits, we try once more with wider criteria (GC-rich
    stretches)."""
    best = None
    for n in range(lens[0], lens[1] + 1):
        rng = range(lo, hi - n + 1) if strand == "+" else range(lo, hi - n + 1)
        for s0 in rng:
            site = seq[s0:s0 + n]
            if "N" in site:
                continue
            p = _ok_primer(site if strand == "+" else revcomp(site), lab, tm_range=tm_rng)
            if p is None:
                continue
            p.update(start=s0, end=s0 + n, strand=strand,
                     score=abs(p["tm"] - TM_TARGET) + abs(p["gc"] - 50.0) / 20.0)
            if p["seq"][-1] in "GC":
                p["score"] -= 0.3
            if best is None or p["score"] < best["score"]:
                best = p
    if best is None and (lens, tm_rng) == (COM_LEN, TM_RANGE):
        return _pick_common(seq, lo, hi, strand, lab, (15, 30), TM_WIDER)
    if best is None and lens == (15, 30) and tm_rng == TM_WIDER:
        for n in range(15, 31):                 # the last attempt: GC 20–80 %
            for s0 in range(lo, hi - n + 1):
                site = seq[s0:s0 + n]
                if "N" in site:
                    continue
                p = _ok_primer(site if strand == "+" else revcomp(site), lab,
                               tm_range=TM_WIDER, struct_max=STRUCT_MAX + 7,
                               gc_range=GC_WIDE)
                if p is None:
                    continue
                p.update(start=s0, end=s0 + n, strand=strand, wide=True,
                         score=abs(p["tm"] - TM_TARGET))
                if best is None or p["score"] < best["score"]:
                    best = p
    return best


def _pick_common_bounded(seq: str, lo: int, hi: int, strand: str,
                          lab: Dict[str, float]) -> Optional[dict]:
    """A common primer whose 3′ end (the end for "−", the start for "+") falls
    inside [lo, hi] — that is how the product gets the required length."""
    lo, hi = max(0, int(lo)), min(len(seq), int(hi))
    if hi <= lo:
        return None
    if strand == "-":
        return _pick_common(seq, max(0, lo - COM_LEN[1]), hi, "-", lab) if hi > lo else None
    return _pick_common(seq, lo, min(len(seq), hi + COM_LEN[1]), "+", lab)


def _allele_primer_relaxed(seq: str, pos: int, allele: str, other: str, strand: str,
                           lab: Dict[str, float], mismatch: bool = True) -> Optional[dict]:
    """An allele-specific primer; when the criteria are too strict for the
    surrounding sequence we relax them step by step and record that in the
    primer's notes."""
    GC_HINT = ("otoczenie SNP jest bogate lub ubogie w GC — starter krótszy (od 15 nt) "
               "albo o wyższej Tm")
    ST, GCW = STRUCT_MAX, GC_WIDE
    steps = [(AS_LEN, TM_WIDE, END_MIN, ST, GC_RANGE, mismatch, ""),
             (AS_WIDE, TM_WIDER, END_MIN, ST, GC_RANGE, mismatch, GC_HINT),
             (AS_WIDE, TM_WIDER, END_MIN, ST + 7, GCW, mismatch,
              GC_HINT + "; dopuszczono GC 20–80 % i silniejszą spinkę/dimer (≤ 52 °C)"),
             (AS_WIDE, TM_WIDER, END_MIN - 5, ST + 7, GCW, mismatch,
              GC_HINT + "; obniżony próg trwałości końca 3′"),
             (AS_WIDE, TM_WIDER, END_MIN - 5, ST + 7, GCW, False,
              "bez celowego drugiego niedopasowania — żaden wariant nie spełnił kryteriów "
              "(specyficzność może być słabsza) [52, 54]")]
    for lens, tm_rng, end_min, st, gcr, mm, why in steps:
        p = _allele_primer(seq, pos, allele, other, strand, lab, mm, end_min, lens, tm_rng,
                           st, gcr)
        if p is not None:
            p["relaxed"] = why
            return p
    return None


def _allele_primer(seq: str, pos: int, allele: str, other: str, strand: str,
                   lab: Dict[str, float], mismatch: bool = True,
                   end_min: float = END_MIN, lens: Tuple[int, int] = AS_LEN,
                   tm_rng: Tuple[float, float] = None,
                   struct_max: float = STRUCT_MAX,
                   gc_rng: Tuple[float, float] = GC_RANGE) -> Optional[dict]:
    """A primer with its 3′ end on the SNP (the alleles) and a deliberate second
    mismatch. strand "+": the sense primer ends at the SNP position; "−": the
    antisense one."""
    best = None
    tm_rng = tm_rng or TM_WIDE
    for n in range(lens[0], lens[1] + 1):
        if strand == "+":
            s0 = pos - n + 1
            if s0 < 0:
                break
            site = seq[s0:pos] + allele
            base = site
            tpl_a = revcomp(seq[s0:pos] + allele)
            tpl_b = revcomp(seq[s0:pos] + other)
        else:
            s1 = pos + n
            if s1 > len(seq):
                break
            site = allele + seq[pos + 1:s1]
            base = revcomp(site)
            tpl_a = allele + seq[pos + 1:s1]
            tpl_b = other + seq[pos + 1:s1]
        if "N" in base:
            continue
        # ARMS: a deliberate second mismatch near the 3′ end — a terminal mismatch
        # on its own is sometimes extended by the polymerase [52, 54]
        variants = []
        if mismatch:
            for mp in MM_POS:
                i = len(base) - mp
                if i < 3:
                    continue
                for b in "ACGT":
                    if b == base[i]:
                        continue
                    variants.append((mp, b, base[:i] + b + base[i + 1:]))
        if not variants:
            variants = [(0, "", base)]
        for mp, mb, cand in variants:
            p = _ok_primer(cand, lab, tm_range=tm_rng, struct_max=struct_max, gc_range=gc_rng)
            if p is None:
                continue
            ta = max(0.0, end_stability(cand, tpl_a, lab))
            tb = max(0.0, end_stability(cand, tpl_b, lab))   # ujemna Tm = brak dupleksu
            if ta < end_min:
                continue                      # the 3′ end is too weak — it will not be extended
            p.update(strand=strand, allele=allele, mm_pos=mp, mm_base=mb,
                     start=(pos - n + 1) if strand == "+" else pos,
                     end=(pos + 1) if strand == "+" else (pos + n),
                     end_match=ta, end_other=tb, dtm=round(ta - tb, 1))
            # first the allele discrimination, then the end stability and the primer Tm
            p["score"] = -p["dtm"] * 2.0 - min(ta, 60.0) / 10.0 + abs(p["tm"] - TM_TARGET) / 2.0
            if best is None or p["score"] < best["score"]:
                best = p
    return best


# ── oznaczenia ──────────────────────────────────────────────────────────────
def design_arms(seq: str, pos: int, alleles: Tuple[str, str], lab: Dict[str, float],
                amp: Tuple[int, int] = ARMS_AMP, mismatch: bool = True) -> dict:
    """ARMS: two allele-specific primers (the same 3′ end) + a common one [52]."""
    notes: List[str] = []
    out: Dict[str, dict] = {}
    best_strand, best_score = None, None
    for strand in ("+", "-"):
        ps = [_allele_primer_relaxed(seq, pos, a, b, strand, lab, mismatch)
              for a, b in (alleles, alleles[::-1])]
        if not all(ps):
            continue
        score = -min(p["dtm"] for p in ps) + abs(ps[0]["tm"] - ps[1]["tm"])
        if best_score is None or score < best_score:
            best_strand, best_score, out = strand, score, {alleles[0]: ps[0], alleles[1]: ps[1]}
    if not out:
        raise ValueError("nie udało się dobrać starterów allelospecyficznych — sekwencja wokół "
                         "SNP jest powtarzalna albo skrajnie uboga/bogata w GC")
    # the common primer is placed so that the REAL product length falls in range
    if best_strand == "+":
        a_start = out[alleles[0]]["start"]
        com = _pick_common_bounded(seq, a_start + amp[0], min(len(seq), a_start + amp[1]),
                                   "-", lab)
        if com is not None:
            size = com["end"] - a_start
    else:
        a_end = out[alleles[0]]["end"]
        com = _pick_common_bounded(seq, max(0, a_end - amp[1]), a_end - amp[0], "+", lab)
        if com is not None:
            size = a_end - com["start"]
    if com is None:
        raise ValueError(f"nie znalazłam startera wspólnego dla produktu {amp[0]}–{amp[1]} bp — "
                         "podaj dłuższą sekwencję wokół SNP albo zmień zakres produktu")
    for a, p in out.items():
        if p["end_other"] <= 0.1:
            notes.append(f"allel {a}: na drugim allelu koniec 3′ nie tworzy trwałego dupleksu "
                         "— to najlepszy możliwy wynik różnicowania")
        elif p["dtm"] < 3.0:
            notes.append(f"allel {a}: trwałość końca 3′ różni się między allelami tylko o "
                         f"{p['dtm']:.1f} °C — dobierz temperaturę przyłączania doświadczalnie "
                         "(gradient) i zawsze używaj kontroli wewnętrznej [52]")
        if p.get("relaxed"):
            notes.append(f"allel {a}: {p['relaxed']}")
    notes.append("każda reakcja ma kontrolę wewnętrzną (druga para starterów na inny odcinek) "
                 "— inaczej brak prążka jest nie do odróżnienia od nieudanej reakcji [52]")
    return {"kind": "ARMS", "strand": best_strand, "alleles": list(alleles),
            "primers": {a: out[a] for a in alleles}, "common": com,
            "product": int(size), "notes": notes}


def design_tetra(seq: str, pos: int, alleles: Tuple[str, str], lab: Dict[str, float],
                 outer: Tuple[int, int] = (300, 600), mismatch: bool = True) -> dict:
    """Tetra-primer ARMS-PCR: two outer primers (the control) and two inner
    allele-specific ones in opposite directions; three bands on a gel [53]."""
    # the alleles can be assigned to the strands two ways — we take the one that
    # works
    inner_f = inner_r = None
    sides = set()
    for a_plus, a_minus in (alleles, alleles[::-1]):
        f = _allele_primer_relaxed(seq, pos, a_plus, a_minus, "+", lab, mismatch)
        r = _allele_primer_relaxed(seq, pos, a_minus, a_plus, "-", lab, mismatch)
        if not f:
            sides.add("+")
        if not r:
            sides.add("−")
        if f and r:
            inner_f, inner_r = f, r
            alleles = (a_plus, a_minus)
            break
    if not inner_f or not inner_r:
        raise ValueError("nie udało się dobrać startera allelospecyficznego na nici "
                         + " i ".join(sorted(sides))
                         + " (Tm, GC albo spinka w tym miejscu) — tetra-ARMS wymaga startera "
                           "na KAŻDEJ nici, więc bywa niemożliwy tam, gdzie zwykły ARMS "
                           "(dwie reakcje) działa")
    # the outer ones: asymmetric, so that the allele products differ in length [53]
    lo_lim = max(0, pos - outer[1] // 2)
    out_f = _pick_common(seq, lo_lim, max(lo_lim + COM_LEN[1], pos - 80), "+", lab)
    hi_lim = min(len(seq), pos + outer[1] // 2)
    out_r = _pick_common(seq, min(pos + 140, hi_lim - COM_LEN[1]), hi_lim, "-", lab)
    if not out_f or not out_r:
        raise ValueError("nie znalazłam starterów zewnętrznych — podaj dłuższą sekwencję "
                         "wokół SNP (potrzeba ok. 600 nt)")
    control = out_r["end"] - out_f["start"]
    prod_a = inner_r["end"] - out_f["start"]          # allele 2 (the inner R primer)
    prod_b = out_r["end"] - inner_f["start"]          # allele 1 (the inner F primer)
    notes: List[str] = []
    for lab_, p in ((alleles[0], inner_f), (alleles[1], inner_r)):
        if p.get("relaxed"):
            notes.append(f"allel {lab_}: {p['relaxed']}")
        if p["dtm"] < 3.0:
            notes.append(f"allel {lab_}: trwałość końca 3′ różni się między allelami tylko o "
                         f"{p['dtm']:.1f} °C — dobierz temperaturę przyłączania doświadczalnie "
                         "(gradient) [52]")
    diff = abs(prod_a - prod_b)
    if diff < 30:
        notes.append(f"produkty allelowe różnią się o {diff} bp — na żelu agarozowym mogą być "
                     "nie do rozróżnienia; przesuń startery zewnętrzne [53]")
    notes.append("prążek kontrolny (startery zewnętrzne) musi być widoczny w każdej reakcji — "
                 "potwierdza, że reakcja zadziałała [53]")
    return {"kind": "tetra-ARMS", "alleles": list(alleles),
            "inner": {alleles[0]: inner_f, alleles[1]: inner_r},
            "outer": {"F": out_f, "R": out_r},
            "sizes": {"control": int(control), alleles[0]: int(prod_b), alleles[1]: int(prod_a)},
            "notes": notes}


def design_hrm(seq: str, pos: int, alleles: Tuple[str, str], lab: Dict[str, float],
               amp: Tuple[int, int] = HRM_AMP) -> dict:
    """HRM: a short amplicon with the SNP; the predicted Tm of both homozygotes
    (engine/melt.py) [55]."""
    from gyracore_primer.engine import melt
    best = None
    for left in range(COM_LEN[0] + 2, min(pos, 60) + 1):
        f = _pick_common(seq, max(0, pos - left - 4), max(1, pos - left + COM_LEN[1]), "+", lab)
        if f is None:
            continue
        for size in range(amp[0], amp[1] + 1, 2):
            end = f["start"] + size
            if end > len(seq) or end <= pos + COM_LEN[0]:
                continue
            r = _pick_common(seq, max(pos + 2, end - COM_LEN[1] - 4), end, "-", lab)
            if r is None or r["end"] <= pos + 1:
                continue
            real = r["end"] - f["start"]
            if not (amp[0] <= real <= amp[1]):
                continue
            mid = abs((pos - f["start"]) / max(1, (r["end"] - f["start"])) - 0.5)
            score = abs(f["tm"] - r["tm"]) + mid * 10.0 + abs(f["tm"] - TM_TARGET) / 4.0
            if best is None or score < best[0]:
                best = (score, f, r)
    if best is None:
        raise ValueError(f"nie znalazłam pary starterów dla amplikonu {amp[0]}–{amp[1]} bp "
                         "wokół SNP — podaj dłuższą sekwencję albo zmień zakres")
    _, f, r = best
    a0, a1 = alleles
    amp_a = seq[f["start"]:r["end"]]
    i = pos - f["start"]
    amp_b = amp_a[:i] + a1 + amp_a[i + 1:]
    mv, mg, dn = float(lab.get("lab_mv", 50.0)), float(lab.get("lab_mg", 3.0)), \
        float(lab.get("lab_dntp", 0.8))
    s_a = melt.summary(amp_a, mv, mg, dn) or {}
    s_b = melt.summary(amp_b, mv, mg, dn) or {}
    tm_a, tm_b = s_a.get("tm"), s_b.get("tm")
    dtm = None if tm_a is None or tm_b is None else round(abs(tm_a - tm_b), 2)
    cls = snp_class((a0, a1))
    notes: List[str] = []
    if cls in (3, 4):
        notes.append(f"SNP klasy {cls} ({a0}/{a1}) — zamiana zachowuje parę zasad, więc "
                     "homozygoty różnią się Tm o mniej niż 0,4 °C. Heterozygotę widać po "
                     "kształcie krzywej (heterodupleksy); do rozróżnienia homozygot dodaj do "
                     "próbki 15 % znanej homozygoty [55]")
    elif cls:
        notes.append(f"SNP klasy {cls} ({a0}/{a1}) — zamiana między parami A::T i G::C; "
                     "homozygoty zwykle różnią się o 0,8–1,4 °C [55]")
    if dtm is not None and dtm < 0.2:
        notes.append(f"przewidywana różnica Tm homozygot {dtm:.2f} °C — za mała, żeby "
                     "rozróżnić je samą Tm; zaplanuj dodanie znanej homozygoty [55]")
    if len(amp_a) > 100:
        notes.append(f"amplikon {len(amp_a)} bp — im krótszy (≤ 50–100 bp), tym wyraźniejsza "
                     "różnica między genotypami [55]")
    notes.append("HRM wymaga barwnika nasycającego (np. LCGreen, EvaGreen) i aparatu "
                 "o wysokiej rozdzielczości topnienia; SYBR Green I w stężeniu do qPCR "
                 "nie wystarcza [55, 56]")
    return {"kind": "HRM", "alleles": list(alleles), "class": cls,
            "F": f, "R": r, "product": len(amp_a), "snp_offset": i + 1,
            "tm": {a0: tm_a, a1: tm_b}, "dtm": dtm,
            "melt": {a0: s_a.get("peaks") or [], a1: s_b.get("peaks") or []},
            "notes": notes}


def design(seq: str, pos: int, alleles: Tuple[str, str], lab: Dict[str, float],
           kinds: Optional[List[str]] = None, name: str = "", **kw) -> dict:
    """All the chosen assays for one SNP."""
    seq = clean(seq)
    if not (0 <= pos < len(seq)):
        raise ValueError("pozycja SNP wykracza poza sekwencję")
    kinds = kinds or ["arms", "hrm"]
    out: Dict[str, object] = {"name": name, "pos": pos, "alleles": list(alleles),
                              "class": snp_class(tuple(alleles)), "length": len(seq),
                              "context": seq[max(0, pos - 15):pos] + "[" + alleles[0] + "/"
                                         + alleles[1] + "]" + seq[pos + 1:pos + 16],
                              "assays": {}, "errors": {}}
    fns = {"arms": design_arms, "tetra": design_tetra, "hrm": design_hrm}
    for k in kinds:
        fn = fns.get(k)
        if fn is None:
            continue
        kwargs = dict(kw)
        if k == "hrm" and "hrm_amp" in kwargs:
            kwargs["amp"] = kwargs["hrm_amp"]          # zakres HRM podawany osobno
        kwargs.pop("hrm_amp", None)
        try:
            out["assays"][k] = fn(seq, pos, tuple(alleles), lab,
                                  **{kk: vv for kk, vv in kwargs.items()
                                     if kk in fn.__code__.co_varnames})
        except ValueError as e:
            out["errors"][k] = str(e)
    return out


# ── wariant z Ensembl + sekwencja z lokalnego genomu ────────────────────────
def fetch_variant(rsid: str, organism: str) -> dict:
    """Wariant z Ensembl (dbSNP): allele, chromosom, pozycja."""
    from gyracore_primer.engine import assay
    ch = assay.SnpChecker(organism)
    d = ch._req(f"/variation/{ch.species}/{rsid.strip()}")          # noqa: SLF001
    if not d:
        raise ValueError(f"nie znalazłam wariantu {rsid} dla gatunku {organism} w Ensembl")
    maps = [m for m in (d.get("mappings") or []) if m.get("seq_region_name")]
    if not maps:
        raise ValueError(f"{rsid}: wariant bez położenia na genomie")
    m = maps[0]
    alleles = [a for a in (m.get("allele_string") or "").split("/") if a in ("A", "C", "G", "T")]
    if len(alleles) < 2:
        raise ValueError(f"{rsid}: allele „{m.get('allele_string')}” nie są pojedynczymi "
                         "zasadami — program genotypuje SNP (nie insercje i delecje)")
    return {"id": d.get("name") or rsid, "chrom": m["seq_region_name"],
            "pos": int(m["start"]), "strand": int(m.get("strand", 1)),
            "alleles": (alleles[0], alleles[1]), "assembly": m.get("assembly_name", ""),
            "maf": d.get("MAF"), "consequence": d.get("most_severe_consequence", "")}


def sequence_around(var: dict, flank: int, genome_db: str = "", organism: str = "") -> str:
    """The sequence around a variant: from the local genome database (no network)
    and, when there is none, from Ensembl."""
    lo, hi = max(1, var["pos"] - flank), var["pos"] + flank
    if genome_db:
        from gyracore_primer.assays import dna
        try:
            _, seq = dna.fetch_locus(genome_db, var["chrom"], lo, hi,
                                        dna.seq_aliases(genome_db))
            return seq
        except RuntimeError:
            pass
    from gyracore_primer.engine import assay
    ch = assay.SnpChecker(organism or "homo_sapiens")
    d = ch._req(f"/sequence/region/{ch.species}/{var['chrom']}:{lo}..{hi}")   # noqa: SLF001
    if not d or not d.get("seq"):
        raise ValueError("nie udało się pobrać sekwencji wokół wariantu (brak lokalnej bazy "
                         "genomu i brak odpowiedzi Ensembl)")
    return clean(d["seq"])


def for_variant(rsid: str, organism: str, lab: Dict[str, float], genome_db: str = "",
                flank: int = 400, kinds: Optional[List[str]] = None, **kw) -> dict:
    """Oznaczenia dla wariantu z bazy (rs…)."""
    var = fetch_variant(rsid, organism)
    seq = sequence_around(var, flank, genome_db, organism)
    pos = min(flank, len(seq) - 1) if var["pos"] > flank else var["pos"] - 1
    a1, a2 = var["alleles"]
    ref = seq[pos]
    if ref not in (a1, a2):                      # wariant opisany na drugiej nici
        rc = {"A": "T", "T": "A", "C": "G", "G": "C"}
        a1, a2 = rc[a1], rc[a2]
    if ref == a2:
        a1, a2 = a2, a1
    res = design(seq, pos, (a1, a2), lab, kinds, name=var["id"], **kw)
    res["variant"] = var
    res["source"] = ("lokalna baza genomu" if genome_db else "Ensembl") + \
                    (f" · {var.get('assembly')}" if var.get("assembly") else "")
    return res


REFERENCES = [
    ("[52]", "Newton CR, Graham A, Heptinstall LE, et al. Analysis of any point mutation in "
             "DNA. The amplification refractory mutation system (ARMS). Nucleic Acids Res "
             "1989;17(7):2503–2516."),
    ("[53]", "Ye S, Dhillon S, Ke X, Collins AR, Day IN. An efficient procedure for genotyping "
             "single nucleotide polymorphisms. Nucleic Acids Res 2001;29(17):e88."),
    ("[54]", "Kwok S, Kellogg DE, McKinney N, et al. Effects of primer-template mismatches on "
             "the polymerase chain reaction: human immunodeficiency virus type 1 model studies. "
             "Nucleic Acids Res 1990;18(4):999–1005."),
    ("[55]", "Liew M, Pryor R, Palais R, et al. Genotyping of single-nucleotide polymorphisms "
             "by high-resolution melting of small amplicons. Clin Chem 2004;50(7):1156–1164."),
    ("[56]", "Wittwer CT, Reed GH, Gundry CN, Vandersteen JG, Pryor RJ. High-resolution "
             "genotyping by amplicon melting analysis using LCGreen. Clin Chem "
             "2003;49(6 Pt 1):853–860."),
]


def for_text(text: str, lab: Dict[str, float], **kw) -> dict:
    """Oznaczenia dla wklejonej sekwencji z zaznaczonym SNP."""
    seq, pos, alleles, name = parse_marked(text)
    return design(seq, pos, alleles, lab, name=name, **kw)


def run(rs: str, text: str, organism: str, genome_db: str, lab: Dict[str, float],
        opts: Optional[dict] = None) -> dict:
    """Input from the program window: an rs number or a pasted sequence."""
    o = dict(opts or {})
    hrm_amp = o.pop("hrm_amp", None)
    if hrm_amp:
        o["hrm_amp"] = tuple(hrm_amp)
    if o.get("amp"):
        o["amp"] = tuple(o["amp"])
    if (rs or "").strip():
        return for_variant(rs.strip(), organism, lab, genome_db, **o)
    return for_text(text, lab, **o)
