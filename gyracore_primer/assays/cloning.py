# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""
gyracore_primer/assays/cloning.py — primers for cloning an ORF (open reading
frame).

The primers amplify the ORF from the ATG codon to the stop codon and carry a 5′
tail: a restriction site with protective bases, or a sequence of your own (an
overlap for enzyme-free joining, e.g. Gibson / In-Fusion, or a vector sequence).

Rules (sources [3], [47], [48]):
  • the annealing part (without the tail) is 18–30 nt with Tm ≥ 60 °C — the
    annealing temperature is chosen from the annealing part, not from the whole
    primer [47];
  • 6 protective bases before the restriction site (Addgene: 3–6, MIT: 4–8)
    [47, 48]; the bases are chosen so that they form no hairpin and no dimer;
  • the enzyme must not cut inside the insert [47] — checked on the whole
    product;
  • the stop codon: kept for a protein without a C-terminal tag (TAA
    recommended), dropped for a C-terminal fusion [48];
  • the reading frame: for an N-terminal fusion the tail length must be a
    multiple of 3 (the program pads it with 1–2 bases and says so in the result)
    [48].

The ORF position comes from the annotation (the CDS in the GenBank record / in
the GTF-GFF file stored in the index). When the index does not have it the
program does not guess the frame — it asks for the data to be refreshed or for
the ORF sequence to be given directly.
"""

from typing import Dict, List, Optional, Tuple

STOPS = ("TAA", "TAG", "TGA")
STRUCT_WARN = 50.0                 # °C — hairpin / dimer of the whole primer (tail included)
TM_DIFF = 5.0                      # °C — the Tm difference of the annealing parts
TAIL_MAX = 60                      # nt — a longer user tail is rejected
ANNEAL = (18, 30)                  # nt of the annealing part
ANNEAL_TM = 60.0                   # °C — the minimum Tm of the annealing part [47, 48]
GUARD_N = 6                        # zasad ochronnych przed miejscem restrykcyjnym
# candidate protective bases — no runs, no palindromes, varied GC
GUARDS = ("TAAGCA", "AATTCC", "GGTACT", "CTTAAG", "ACTGGA", "TTCAGC")


def revcomp(s: str) -> str:
    return s.translate(str.maketrans("ACGTacgtNn", "TGCAtgcaNn"))[::-1]


def clean(s: str) -> str:
    return "".join(c for c in (s or "").upper() if c.isalpha()).replace("U", "T")


# ── enzymy restrykcyjne (REBASE przez Biopython [50]) ────────────────────────
#: suggested enzymes — the usual cloning sites of vectors; the user may give
#: any other enzyme known to REBASE
SUGGESTED = ("EcoRI", "BamHI", "HindIII", "XhoI", "SalI", "NotI", "NdeI", "XbaI",
             "KpnI", "SacI", "PstI", "SpeI", "BglII", "NcoI", "NheI", "AgeI",
             "MluI", "EcoRV", "SmaI", "AscI")


def enzyme(name: str):
    """Enzym z REBASE (Biopython). Zwraca obiekt albo None."""
    from Bio import Restriction
    return getattr(Restriction, (name or "").strip(), None)


def enzyme_info(name: str) -> Optional[dict]:
    e = enzyme(name)
    if e is None or not getattr(e, "site", ""):
        return None
    try:
        ends = ("tępe końce" if e.is_blunt() else
                "koniec 5′ wystający" if e.is_5overhang() else "koniec 3′ wystający")
    except Exception:                                        # noqa: BLE001
        ends = ""
    return {"name": str(e), "site": e.site, "pattern": e.elucidate(), "ends": ends,
            "size": e.size, "suppliers": len(e.supplier_list())}


def enzyme_sites(name: str, seq: str) -> List[int]:
    """The (1-based) positions where the enzyme cuts the sequence — used to check
    for internal sites."""
    e = enzyme(name)
    if e is None:
        return []
    from Bio.Seq import Seq
    try:
        return list(e.search(Seq(seq)))
    except Exception:                                        # noqa: BLE001
        return []


# ── ORF ──────────────────────────────────────────────────────────────────────
def orf_from_cds(seq: str, start: int, end: int, partial: bool = False) -> Tuple[int, int, List[str]]:
    """Sprawdza ORF z adnotacji. Zwraca (start, koniec, uwagi); koniec zawiera
    kodon stop, gdy adnotacja go obejmuje."""
    notes: List[str] = []
    if start < 0 or end > len(seq) or end - start < 6:
        raise ValueError("położenie ORF z adnotacji wykracza poza sekwencję")
    orf = seq[start:end]
    if partial or len(orf) % 3:
        notes.append("CDS w adnotacji jest niepełny (nie jest wielokrotnością 3) — "
                     "sprawdź ramkę odczytu w rekordzie źródłowym")
    if not orf.startswith("ATG"):
        notes.append(f"CDS nie zaczyna się od ATG (jest {orf[:3]}) — tak jest w adnotacji")
    if orf[-3:] not in STOPS:
        notes.append("CDS nie kończy się kodonem stop — w adnotacji RefSeq kodon stop "
                     "zwykle należy do CDS; sprawdź rekord")
    inner = [i for i in range(0, len(orf) - 3, 3) if orf[i:i + 3] in STOPS]
    if inner:
        notes.append(f"kodon stop wewnątrz ramki (pozycja {inner[0] + 1} w ORF) — "
                     "sprawdź wariant transkryptu")
    return start, end, notes


def longest_orf(seq: str) -> Optional[Tuple[int, int]]:
    """The longest ATG...stop frame (for information only — the program does not
    use it for design, because the frame can differ from the annotation)."""
    best = None
    for frame in range(3):
        i = frame
        while i < len(seq) - 2:
            if seq[i:i + 3] == "ATG":
                j = i
                while j < len(seq) - 2:
                    if seq[j:j + 3] in STOPS:
                        if best is None or (j + 3 - i) > (best[1] - best[0]):
                            best = (i, j + 3)
                        break
                    j += 3
                i = j + 3 if j > i else i + 3
            else:
                i += 3
    return best


# ── startery ────────────────────────────────────────────────────────────────
def _tm(seq: str, lab: Dict[str, float]) -> float:
    import primer3
    return round(primer3.calc_tm(seq, mv_conc=float(lab.get("lab_mv", 50.0)),
                                 dv_conc=float(lab.get("lab_mg", 3.0)),
                                 dntp_conc=float(lab.get("lab_dntp", 0.8)),
                                 dna_conc=float(lab.get("lab_primer_nm", 500.0))), 1)


def _anneal(seq: str, lab: Dict[str, float], rev: bool) -> Tuple[str, float, List[str]]:
    """The annealing part from the end of the ORF: the shortest one with
    Tm ≥ 60 °C within 18–30 nt."""
    notes: List[str] = []
    best = ""
    for n in range(ANNEAL[0], ANNEAL[1] + 1):
        part = seq[-n:] if rev else seq[:n]
        if len(part) < n:
            break
        best = part
        if _tm(revcomp(part) if rev else part, lab) >= ANNEAL_TM:
            break
    else:
        notes.append(f"część wiążąca {ANNEAL[1]} nt ma Tm < {ANNEAL_TM:g} °C — ORF ubogi "
                     "w G/C; wydłuż starter ręcznie albo obniż temperaturę przyłączania")
    out = revcomp(best) if rev else best
    if _tm(out, lab) < ANNEAL_TM and not notes:
        notes.append(f"Tm części wiążącej < {ANNEAL_TM:g} °C")
    return out, _tm(out, lab), notes


def _struct(seq: str, lab: Dict[str, float]) -> Dict[str, float]:
    import primer3
    kw = dict(mv_conc=float(lab.get("lab_mv", 50.0)), dv_conc=float(lab.get("lab_mg", 3.0)),
              dntp_conc=float(lab.get("lab_dntp", 0.8)),
              dna_conc=float(lab.get("lab_primer_nm", 500.0)))
    return {"hairpin": round(primer3.calc_hairpin(seq, **kw).tm, 1),
            "homodimer": round(primer3.calc_homodimer(seq, **kw).tm, 1)}


def _guard(site: str, anneal: str, lab: Dict[str, float], n: int) -> str:
    """The protective bases before the restriction site: the candidate that gives
    the lowest hairpin and dimer for the whole primer."""
    if n <= 0:
        return ""
    best, best_score = "", None
    for g in GUARDS:
        gg = (g * 3)[:n]
        cand = gg + site + anneal
        st = _struct(cand, lab)
        score = max(st["hairpin"], st["homodimer"])
        if best_score is None or score < best_score:
            best, best_score = gg, score
    return best


def build_primer(anneal: str, enz: Optional[str], extra: str, lab: Dict[str, float],
                 guard_n: int = GUARD_N, frame_fill: int = 0) -> dict:
    """A primer = [protective bases][enzyme site][frame padding][custom tail]
    [annealing part]. Returns a description of the primer (sequence, Tm of the
    annealing part and of the whole)."""
    notes: List[str] = []
    site = ""
    if enz:
        info = enzyme_info(enz)
        if info is None:
            raise ValueError(f"nie znam enzymu „{enz}” (nazwa jak w REBASE, np. EcoRI)")
        site = info["site"]
        if "N" in site or not site.isalpha():
            raise ValueError(f"{enz}: miejsce {site} nie jest jednoznaczną sekwencją — "
                             "wybierz inny enzym")
    extra = clean(extra)
    if len(extra) > TAIL_MAX:
        raise ValueError(f"własny ogon ma {len(extra)} nt (max {TAIL_MAX})")
    fill = "A" * frame_fill if frame_fill else ""
    guard = _guard(site, fill + extra + anneal, lab, guard_n) if site else ""
    seq = guard + site + fill + extra + anneal
    st = _struct(seq, lab)
    return {"seq": seq, "guard": guard, "site": site, "fill": fill, "extra": extra,
            "anneal": anneal, "enzyme": enz or "", "len": len(seq),
            "tm_anneal": _tm(anneal, lab), "tm_full": _tm(seq, lab),
            "gc": round(100.0 * sum(c in "GC" for c in seq) / len(seq), 1),
            "hairpin": st["hairpin"], "homodimer": st["homodimer"], "notes": notes}


def design(seq: str, cds: Tuple[int, int], lab: Dict[str, float],
           enz_f: str = "", enz_r: str = "", extra_f: str = "", extra_r: str = "",
           keep_stop: bool = True, keep_frame: bool = False, guard_n: int = GUARD_N,
           cds_partial: bool = False, name: str = "",
           sanger: Optional[dict] = None) -> dict:
    """A primer pair for cloning an ORF. cds = (start, end) 0-based, half-open,
    from the annotation (the end usually includes the stop codon)."""
    import primer3
    seq = clean(seq)
    start, end, notes = orf_from_cds(seq, cds[0], cds[1], cds_partial)
    orf = seq[start:end]
    stop_codon = orf[-3:] if orf[-3:] in STOPS else ""
    body = orf[:-3] if stop_codon else orf          # ORF bez kodonu stop
    if keep_stop and not stop_codon:
        notes.append("w adnotacji nie ma kodonu stop — do produktu nie dodano żadnego; "
                     "przy białku bez znacznika C-końcowego dopisz kodon stop (zalecany TAA)")
    target = orf if keep_stop and stop_codon else body
    if not keep_stop and stop_codon:
        notes.append("kodon stop pominięty (fuzja z C-końcowym znacznikiem) — sprawdź, czy "
                     "ORF jest w jednej ramce ze znacznikiem w wektorze")
    f_anneal, tm_f, n1 = _anneal(target, lab, rev=False)
    r_anneal, tm_r, n2 = _anneal(target, lab, rev=True)
    notes += n1 + n2
    fill_f = 0
    if keep_frame:
        # the enzyme cuts the protective bases off, and the restriction site is
        # restored after ligation — the frame is counted from the start of the site
        # (or from the start of the custom tail)
        head = len(clean(extra_f)) + (len(enzyme_info(enz_f)["site"]) if enz_f else 0)
        fill_f = (3 - head % 3) % 3
        notes.append("ramka odczytu (fuzja N-końcowa): od początku "
                     + ("miejsca restrykcyjnego" if enz_f else "własnego ogonu")
                     + f" do ATG jest {head + fill_f} zasad"
                     + (f" (dodano {fill_f})" if fill_f else "")
                     + " — wielokrotność 3. SPRAWDŹ w mapie wektora, w której ramce kończy "
                       "się znacznik N-końcowy")
    F = build_primer(f_anneal, enz_f, extra_f, lab, guard_n if enz_f else 0, fill_f)
    R = build_primer(r_anneal, enz_r, extra_r, lab, guard_n if enz_r else 0, 0)
    het = primer3.calc_heterodimer(F["seq"], R["seq"],
                                   mv_conc=float(lab.get("lab_mv", 50.0)),
                                   dv_conc=float(lab.get("lab_mg", 3.0)),
                                   dntp_conc=float(lab.get("lab_dntp", 0.8)),
                                   dna_conc=float(lab.get("lab_primer_nm", 500.0)))
    product = F["seq"] + target[len(F["anneal"]):len(target) - len(R["anneal"])] \
        + revcomp(R["seq"])
    # restriction sites inside the product (the tails aside)
    internal: List[dict] = []
    for lab_, enz in (("F", enz_f), ("R", enz_r)):
        if not enz:
            continue
        hits = [p for p in enzyme_sites(enz, product)
                if len(F["seq"]) < p <= len(product) - len(R["seq"])]
        if hits:
            internal.append({"enzyme": enz, "n": len(hits), "pos": hits[:10], "primer": lab_})
    for it in internal:
        notes.append(f"{it['enzyme']} tnie wewnątrz insertu ({it['n']} ×, np. pozycja "
                     f"{it['pos'][0]}) — wybierz inny enzym [47]")
    if enz_f and enz_r and enz_f == enz_r:
        notes.append("ten sam enzym po obu stronach — insert może się wstawić w odwrotnej "
                     "orientacji; wektor trzeba defosforylować")
    for lab_, pr in (("F", F), ("R", R)):
        if max(pr["hairpin"], pr["homodimer"]) > STRUCT_WARN:
            notes.append(f"starter {lab_}: spinka {pr['hairpin']:.0f} °C / homodimer "
                         f"{pr['homodimer']:.0f} °C (> {STRUCT_WARN:g} °C) — liczone dla CAŁEGO "
                         "startera z ogonem; w pierwszych cyklach wiąże się tylko część "
                         "pasująca do matrycy, ale przy słabej reakcji zmień zasady ochronne")
    if het.tm > STRUCT_WARN:
        notes.append(f"heterodimer F–R {het.tm:.0f} °C (> {STRUCT_WARN:g} °C) — przy ogonach "
                     "z tym samym enzymem to normalne; sprawdź produkt na żelu")
    if abs(F["tm_anneal"] - R["tm_anneal"]) > TM_DIFF:
        notes.append(f"różnica Tm części wiążących {abs(F['tm_anneal'] - R['tm_anneal']):.1f} °C "
                     f"(> {TM_DIFF:g} °C)")
    for lab_, enz in (("F", enz_f), ("R", enz_r)):
        site_ = enzyme_info(enz)["site"] if enz else ""
        if "ATG" in site_ and lab_ == "F":
            notes.append(f"miejsce {enz} ({site_}) zawiera ATG — w wektorach ekspresyjnych "
                         "zwykle to ono jest kodonem startu; wtedy usuń ATG z części wiążącej "
                         "startera F (program go nie usuwa, bo zależy to od wektora)")
    aa = len(body) // 3
    seq_plan = None
    if sanger:
        from gyracore_primer.assays import sanger
        try:
            seq_plan = sanger.plan(product, lab, name=name, **{
                k: v for k, v in sanger.items() if k in ("read_usable", "both_strands")})
        except ValueError as e:
            notes.append(f"sekwencjonowanie: {e}")
    return {"sanger": seq_plan, "name": name, "orf": {"start": start, "end": end, "len": len(orf), "aa": aa,
                                  "stop": stop_codon, "partial": cds_partial},
            "F": F, "R": R, "product_len": len(product), "product": product,
            "insert_len": len(target), "keep_stop": bool(keep_stop and stop_codon),
            "heterodimer": round(het.tm, 1), "internal_sites": internal,
            "notes": list(dict.fromkeys(notes)),
            "lab": dict(lab), "guard_n": guard_n}


REFERENCES = [
    ("[47]", "Addgene: Plasmid Cloning by PCR (with Protocols). addgene.org/protocols/"
             "pcr-cloning/ (18–21 bp of annealing sequence; 3–6 bases before the restriction "
             "site; the enzyme must not cut inside the insert; annealing temperature from the "
             "Tm of the annealing part). Protocol/teaching material, not peer-reviewed; the numbers taken from it are program settings backed by laboratory practice, not a standard (checked 2026-12-09)."),
    ("[48]", "MIT OpenCourseWare 7.15 Experimental Molecular Genetics, Spring 2015: "
             "General guidelines for primer design (MIT7_15S15_Primer_design.pdf; primer "
             "18–22 nt, Tm 55–65 °C, GC 40–60 %; 4–8 extra bases 5′ of the restriction site; "
             "start and stop codons; frame match with an N- and C-terminal tag; overlap with "
             "Tm ≥ 60 °C). Protocol/teaching material, not peer-reviewed; the numbers taken from it are program settings backed by laboratory practice, not a standard (checked 2026-12-09)."),
    ("[50]", "Roberts RJ, Vincze T, Posfai J, Macelis D. REBASE: a database for DNA "
             "restriction and modification: enzymes, genes and genomes. Nucleic Acids Res "
             "2023;51(D1):D629–D630 (enzyme recognition sites; data via Biopython "
             "Bio.Restriction)."),
]


# ── input: a gene from the local index or a sequence of your own ────────────
def transcript_options(query: str, local_db: str) -> dict:
    """The variants of a gene from the local index + which one has an ORF in the
    annotation."""
    from gyracore_primer.data import datasets
    from gyracore_primer.engine import design as eng
    db = datasets.LocalRefSeq(local_db)
    gid, sym, txs = db.transcripts_for(query)
    main, label = eng.choose_main_transcript(txs)
    out = []
    for t in txs:
        out.append({"accession": t.accession, "length": t.length,
                    "coding": t.is_coding, "description": t.description,
                    "cds": [t.cds_start, t.cds_end] if t.cds_start >= 0 else None,
                    "aa": (t.cds_end - t.cds_start) // 3 - 1 if t.cds_start >= 0 else 0,
                    "main": t.accession == main.accession})
    return {"gene_id": gid, "symbol": sym, "main": main.accession, "main_label": label,
            "transcripts": out, "has_cds": db.has_cds()}


def for_gene(query: str, local_db: str, lab: Dict[str, float], accession: str = "",
             **kw) -> dict:
    """Primers for cloning the ORF of a gene from the local index (the ORF comes
    from the annotation)."""
    from gyracore_primer.data import datasets
    from gyracore_primer.engine import design as eng
    db = datasets.LocalRefSeq(local_db)
    gid, sym, txs = db.transcripts_for(query)
    if not txs:
        raise ValueError(f"nie znaleziono wariantów genu „{query}” w lokalnej bazie")
    t, label = eng.choose_main_transcript(txs, accession or None)
    if t.cds_start < 0:
        if not db.has_cds():
            raise ValueError(
                "lokalny indeks nie zawiera położenia ORF (CDS) — zbudowano go wcześniejszą "
                "wersją programu. Kliknij „Pobierz / uzupełnij w wybranym folderze” na stronie "
                "„Dane i bazy” (indeks zostanie przebudowany z pobranych plików), albo wklej "
                "sekwencję ORF w polu obok")
        raise ValueError(f"{t.accession}: adnotacja nie ma CDS (wariant niekodujący?) — "
                         "wybierz inny wariant albo wklej sekwencję ORF")
    res = design(t.sequence, (t.cds_start, t.cds_end), lab,
                 cds_partial=t.cds_partial, name=sym or query, **kw)
    res["source"] = {"gene_id": gid, "symbol": sym, "accession": t.accession,
                     "label": label, "description": t.description,
                     "length": t.length, "origin": "lokalna baza RefSeq (CDS z adnotacji)",
                     "variants": len(txs)}
    return res


def for_sequence(text: str, lab: Dict[str, float], cds: Optional[Tuple[int, int]] = None,
                 name: str = "", **kw) -> dict:
    """Primers for cloning from a pasted sequence. Without a given range the
    sequence MUST be the ORF itself (ATG...stop) — the program does not guess
    the reading frame."""
    from gyracore_primer.engine import design as eng
    recs = eng.parse_fasta_text(text, max_len=200000) if ">" in (text or "") else []
    if recs:
        seq = clean(recs[0]["seq"])
        name = name or recs[0].get("gene") or recs[0]["id"]
    else:
        seq = clean(text)
    if len(seq) < 60:
        raise ValueError("sekwencja ma mniej niż 60 nt — wklej ORF (ATG…stop) albo transkrypt "
                         "z zakresem ORF")
    if cds is None:
        if not seq.startswith("ATG") or seq[-3:] not in STOPS or len(seq) % 3:
            raise ValueError("wklejona sekwencja nie jest ORF (oczekiwane: ATG na początku, "
                             "kodon stop na końcu, długość podzielna przez 3). Podaj zakres "
                             "ORF albo wklej sam ORF — program nie zgaduje ramki odczytu")
        cds = (0, len(seq))
    res = design(seq, cds, lab, name=name or "sekwencja", **kw)
    res["source"] = {"accession": name or "sekwencja", "label": "wklejona sekwencja",
                     "description": "", "length": len(seq),
                     "origin": "sekwencja użytkownika", "variants": 1}
    return res
