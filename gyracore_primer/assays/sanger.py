# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""
gyracore_primer/assays/sanger.py — primers for Sanger sequencing (verifying a
construct).

A sequencing plan: how many reactions and which primers are needed to read the
whole insert (or any PCR product), so that every base is read — optionally on
both strands.

Rules (sources [51], [48]):
  • one good reaction gives 300–900 bases of usable read [51]; the program
    assumes 700 by default and lets you adjust that to your laboratory;
  • the start of a read (about 50 bases after the primer) is usually unreliable,
    so the primer has to sit 50–300 nt before the region to be read [51];
  • the primer must match in only one place in the whole construct [51];
  • length 18–26 nt, GC 40–60 %, Tm 55–65 °C, no hairpins or dimers [48].

The program checks uniqueness in the sequence YOU GIVE (the insert with its
tails, and the vector stretches too if you paste them). It does not know the
vector, so it reminds you to check the primer against the vector map as well.
"""

from typing import Dict, List, Optional, Tuple

READ_USABLE = 700                  # bases of usable read (300–900 [51])
DEAD = 50                          # the unreadable start of a read [51]
DIST_MIN, DIST_MAX = 50, 300       # starter tyle przed odczytywanym miejscem [51]
LEN = (18, 26)                     # nt
TM_RANGE = (55.0, 65.0)            # °C [48]
TM_OPT = 60.0
GC_RANGE = (40.0, 60.0)            # % [48]
STRUCT_MAX = 45.0                  # °C — spinka / homodimer startera
MAX_PRIMERS = 40                   # a guard for very long sequences


def revcomp(s: str) -> str:
    return s.translate(str.maketrans("ACGTacgtNn", "TGCAtgcaNn"))[::-1]


def clean(s: str) -> str:
    return "".join(c for c in (s or "").upper() if c.isalpha()).replace("U", "T")


def _tm(seq: str, lab: Dict[str, float]) -> float:
    import primer3
    return round(primer3.calc_tm(seq, mv_conc=float(lab.get("lab_mv", 50.0)),
                                 dv_conc=float(lab.get("lab_mg", 3.0)),
                                 dntp_conc=float(lab.get("lab_dntp", 0.8)),
                                 dna_conc=float(lab.get("lab_primer_nm", 500.0))), 1)


def _struct(seq: str, lab: Dict[str, float]) -> Tuple[float, float]:
    import primer3
    kw = dict(mv_conc=float(lab.get("lab_mv", 50.0)), dv_conc=float(lab.get("lab_mg", 3.0)),
              dntp_conc=float(lab.get("lab_dntp", 0.8)),
              dna_conc=float(lab.get("lab_primer_nm", 500.0)))
    return (round(primer3.calc_hairpin(seq, **kw).tm, 1),
            round(primer3.calc_homodimer(seq, **kw).tm, 1))


def _runs(seq: str) -> int:
    best = run = 1
    for i in range(1, len(seq)):
        run = run + 1 if seq[i] == seq[i - 1] else 1
        best = max(best, run)
    return best


def occurrences(seq: str, template: str) -> int:
    """How many times the primer matches the template exactly (both strands)."""
    both = template + "\u0000" + revcomp(template)
    n, i = 0, both.find(seq)
    while i >= 0:
        n += 1
        i = both.find(seq, i + 1)
    return n


def _candidate(template: str, end: int, strand: str, lab: Dict[str, float]) -> Optional[dict]:
    """The best primer whose 3′ end falls at position `end` (0-based, the first
    base AFTER the primer). strand: "+" reads to the right, "-" to the left."""
    best = None
    for n in range(LEN[0], LEN[1] + 1):
        if strand == "+":
            lo, hi = end - n, end
            if lo < 0:
                break
            site = template[lo:hi]
            seq = site
        else:
            lo, hi = end, end + n
            if hi > len(template):
                break
            site = template[lo:hi]
            seq = revcomp(site)
        if len(seq) < n or "N" in seq:
            continue
        gc = 100.0 * sum(c in "GC" for c in seq) / n
        tm = _tm(seq, lab)
        if not (TM_RANGE[0] <= tm <= TM_RANGE[1]) or not (GC_RANGE[0] <= gc <= GC_RANGE[1]):
            continue
        if _runs(seq) > 4 or occurrences(site, template) != 1:
            continue
        hp, hd = _struct(seq, lab)
        if max(hp, hd) > STRUCT_MAX:
            continue
        score = abs(tm - TM_OPT) + abs(gc - 50.0) / 10.0 + max(0.0, max(hp, hd) - 30.0) / 10.0
        if seq[-1] in "GC":
            score -= 0.3                      # anchoring the 3′ end
        if best is None or score < best["score"]:
            best = {"seq": seq, "strand": strand, "start": lo, "end": hi, "len": n,
                    "tm": tm, "gc": round(gc, 1), "hairpin": hp, "homodimer": hd,
                    "score": round(score, 3)}
    return best


def _pick(template: str, target: int, strand: str, lab: Dict[str, float]) -> Optional[dict]:
    """A primer reading from position `target`: its 3′ end 50–300 nt before it (on
    the right side) [51]. The closer to the target, the better."""
    best = None
    for dist in range(DIST_MIN, DIST_MAX + 1):
        end = target - dist if strand == "+" else target + dist
        if strand == "+" and end - LEN[1] < 0:
            continue
        if strand == "-" and end + LEN[1] > len(template):
            continue
        c = _candidate(template, end, strand, lab)
        if c is None:
            continue
        c["dist"] = dist
        c["read_from"] = (end + DEAD) if strand == "+" else (end - DEAD)
        if best is None or c["score"] + dist / 1000.0 < best["score"] + best["dist"] / 1000.0:
            best = c
    return best


def plan(seq: str, lab: Dict[str, float], read_usable: int = READ_USABLE,
         both_strands: bool = True, region: Optional[Tuple[int, int]] = None,
         name: str = "") -> dict:
    """A sequencing plan for the stretch `region` (the whole sequence by default).
    Returns the primers (and the reads from the vector), the coverage and
    notes."""
    seq = clean(seq)
    if len(seq) < 100:
        raise ValueError("sekwencja ma mniej niż 100 nt — sekwencjonowanie Sangera planuje się "
                         "dla dłuższych odcinków")
    read_usable = max(300, min(900, int(read_usable or READ_USABLE)))
    lo, hi = region or (0, len(seq))
    lo, hi = max(0, lo), min(len(seq), hi)
    # a vector primer sits 50–300 nt before the insert, so it will certainly read
    # at least that many of its bases (a cautious figure — a reaction usually gives
    # more):
    vector_read = max(0, read_usable - DIST_MAX)
    notes: List[str] = []
    reads: List[dict] = []

    def walk(strand: str) -> None:
        """Primers along one strand; the first read comes from the vector."""
        edge = lo if strand == "+" else hi
        pos = edge
        vec = {"strand": strand, "vector": True, "seq": "", "tm": 0.0, "gc": 0.0,
               "covers": ((lo, min(hi, lo + vector_read)) if strand == "+"
                          else (max(lo, hi - vector_read), hi))}
        while (pos < hi) if strand == "+" else (pos > lo):
            p = _pick(seq, pos, strand, lab)
            if p is None and pos == edge:
                # the edge cannot be read by a primer inside the insert — we take the vector
                reads.append(vec)
                pos = vec["covers"][1] if strand == "+" else vec["covers"][0]
                continue
            if p is None:
                notes.append(f"brak startera na nici „{strand}” "
                             + (f"przed pozycją {pos + 1}" if strand == "+"
                                else f"za pozycją {pos}")
                             + " (miejsce wiązania powtarza się albo ma złe GC) — zaplanuj "
                               "odczyt ręcznie")
                return
            p = dict(p, vector=False)
            p["covers"] = ((p["read_from"], min(hi, p["end"] + read_usable)) if strand == "+"
                           else (max(lo, p["start"] - read_usable), p["read_from"]))
            reads.append(p)
            nxt = p["covers"][1] if strand == "+" else p["covers"][0]
            if (nxt <= pos) if strand == "+" else (nxt >= pos):
                notes.append("plan nie posuwa się dalej — sprawdź sekwencję")
                return
            pos = nxt
            if len(reads) >= MAX_PRIMERS:
                notes.append(f"przerwano po {MAX_PRIMERS} reakcjach — odcinek jest bardzo długi")
                return

    walk("+")
    if both_strands:
        walk("-")
    if any(r["vector"] for r in reads):
        notes.append("brzegi wstawki odczytaj starterami z wektora (np. M13, T7, SP6, CMV) — "
                     "program nie zna sekwencji wektora, więc ich nie dobiera; przyjęto "
                     f"ostrożnie {vector_read} zasad odczytu w głąb wstawki [51]")

    plus = [0] * len(seq)
    minus = [0] * len(seq)
    for r in reads:
        a, b = int(r["covers"][0]), int(r["covers"][1])
        tgt = plus if r["strand"] == "+" else minus
        for i in range(max(0, a), min(len(seq), b)):
            tgt[i] += 1
    target = range(lo, hi)
    n_once = sum(1 for i in target if plus[i] or minus[i])
    n_both = sum(1 for i in target if plus[i] and minus[i])
    gaps, start_gap = [], None
    for i in target:
        if not (plus[i] or minus[i]) and start_gap is None:
            start_gap = i
        elif (plus[i] or minus[i]) and start_gap is not None:
            gaps.append((start_gap + 1, i))
            start_gap = None
    if start_gap is not None:
        gaps.append((start_gap + 1, hi))
    if gaps:
        notes.append("odcinki bez odczytu (1-based): "
                     + ", ".join(f"{a}–{b}" for a, b in gaps[:6]))
    if both_strands and n_both < (hi - lo):
        notes.append(f"obie nici pokrywają {n_both} z {hi - lo} zasad — resztę potwierdź "
                     "dodatkową reakcją, jeśli wynik ma być rozstrzygający")
    for r in reads:
        r.pop("score", None)
    return {"name": name, "length": len(seq), "region": [lo, hi],
            "read_usable": read_usable, "vector_read": vector_read,
            "both_strands": bool(both_strands), "primers": reads,
            "n_reactions": len(reads), "n_primers": sum(1 for r in reads if not r["vector"]),
            "covered": n_once, "covered_both": n_both, "gaps": gaps,
            "notes": list(dict.fromkeys(notes)), "lab": dict(lab)}


REFERENCES = [
    ("[51]", "Addgene: Protocol — How to Perform Sequence Analysis. addgene.org/protocols/"
             "sequence-analysis/ (the primer must match only once in the whole construct; "
             "50–300 nt from the region to be read; a good reaction gives 300–900 bases of "
             "usable read; the start and the end of a read are often unreliable). Protocol/teaching material, not peer-reviewed; the numbers taken from it are program settings backed by laboratory practice, not a standard (checked 2026-12-09)."),
]
