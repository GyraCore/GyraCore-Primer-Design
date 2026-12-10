# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""
gyracore_primer/assays/validation.py — the worksheet for validating primer pairs
in the laboratory.

For every pair: a standard-curve template (a dilution series with replicates)
with formulas for the slope, the efficiency E = 10^(−1/slope) − 1 and R², the
NTC and −RT controls, and the melt curve (number of peaks, measured Tm against
the predicted one). The user fills in only Cq values and observations — the
sheet computes the rest. The acceptance thresholds are on the "Criteria" sheet
and can be changed.

The module imports neither the engine nor the GUI.
"""

import csv
import os
import re
from typing import List

# default thresholds (editable on the "Criteria" sheet)
EFF_MIN, EFF_MAX, R2_MIN, FOLD = 90, 110, 0.98, 10

SOURCES_PL = [
    "Wydajność 90–110 % i R² ≥ 0,98 — kryteria powszechnie stosowane w przewodnikach "
    "producentów (np. Bio-Rad, The Ultimate qPCR Assay Design Guide); zob. też Taylor i in. "
    "2019 [16]. Dostosuj je do wymagań swojej pracowni.",
    "MIQE 2.0 [5]: podaj wydajność każdego testu, zakres dynamiczny i granicę wykrywalności; "
    "Cq przelicz na ilości z poprawką na wydajność.",
    "Wydajność z nachylenia krzywej standardowej: E = 10^(−1/nachylenie) − 1 "
    "(nachylenie −3,32 ≈ 100 %).",
    "Przewidywana Tm topnienia to wynik modelu (bez pomiaru): bezwzględna Tm zależy od buforu "
    "i barwnika; ważny jest jeden pik i stała Tm między próbkami [18].",
]
SOURCES_EN = [
    "Efficiency 90–110% and R² ≥ 0.98 — criteria commonly used in manufacturers' guides "
    "(e.g. Bio-Rad, The Ultimate qPCR Assay Design Guide); see also Taylor et al. 2019 [16]. "
    "Adjust them to your laboratory's requirements.",
    "MIQE 2.0 [5]: report the efficiency of each assay, the dynamic range and the limit of "
    "detection; convert Cq to efficiency-corrected quantities.",
    "Efficiency from the slope of the standard curve: E = 10^(−1/slope) − 1 "
    "(slope −3.32 ≈ 100%).",
    "The predicted melt Tm is a model result (not a measurement): the absolute Tm depends on the "
    "buffer and dye; what matters is a single peak and a constant Tm across samples [18].",
]

T = {
    "pl": {
        "criteria": "Kryteria", "summary": "Podsumowanie",
        "title": "Arkusz walidacji testów qPCR",
        "how": "Wpisz Cq w żółte komórki arkusza każdej pary (seria rozcieńczeń cDNA lub "
               "matrycy, kolejne punkty rozcieńczane „krotność” razy). Nieamplifikowane NTC "
               "i −RT oznacz tekstem „brak”. Arkusz policzy nachylenie, wydajność i R².",
        "eff_min": "Wydajność minimalna [%]", "eff_max": "Wydajność maksymalna [%]",
        "r2_min": "R² minimalne", "fold": "Krotność rozcieńczenia",
        "sources": "Uwagi i źródła",
        "gene": "Gen", "acc": "Akcesja", "pair": "Para", "F": "Starter F", "R": "Starter R",
        "P": "Sonda", "amp": "Amplikon [bp]", "pred": "Przewidywana Tm topnienia [°C]",
        "rec": "Rekomendowana in silico", "yes": "tak", "no": "nie — sprawdź uwagi w raporcie",
        "curve": "Krzywa standardowa",
        "cols": ["Punkt", "Rozcieńczenie", "Ilość względna", "log10(ilość)"],
        "cq": "Cq", "mean": "Średnia Cq", "sd": "SD",
        "slope": "Nachylenie", "icpt": "Punkt przecięcia", "r2": "R²",
        "eff": "Wydajność", "eff_ok": "Wydajność w zakresie", "r2_ok": "R² ≥ progu",
        "controls": "Kontrole", "ntc": "NTC — Cq", "rt": "−RT — Cq",
        "peaks": "Krzywa topnienia — liczba pików", "tm": "Zmierzona Tm [°C]",
        "dtm": "Różnica od przewidywanej [°C]", "status": "Ocena",
        "ntc_ok": "NTC bez produktu", "rt_ok": "−RT bez produktu", "peak_ok": "Jeden pik",
        "overall": "Wynik walidacji",
        "OK": "OK", "BAD": "POZA ZAKRESEM", "CHECK": "SPRAWDŹ", "PASS": "ZALICZONY",
        "none": "brak",
        "sum_cols": ["Gen", "Para", "Amplikon [bp]", "Przewidywana Tm [°C]", "Nachylenie",
                     "Wydajność", "R²", "Wydajność OK", "R² OK", "Jeden pik", "NTC", "−RT",
                     "Wynik"],
        "inputs": "Żółte komórki — do wpisania.",
        "rt_hint": "Produkt w −RT: porównaj jego Cq z Cq próbki z RT (gDNA).",
        "ntc_hint": "Produkt w NTC: sprawdź Tm (dimery starterów mają niższą Tm) i odczynniki.",
    },
    "en": {
        "criteria": "Criteria", "summary": "Summary",
        "title": "qPCR assay validation worksheet",
        "how": "Enter Cq values in the yellow cells of each pair's sheet (dilution series of "
               "cDNA or template, each point diluted “fold” times). Mark non-amplified NTC and "
               "−RT with the text “none”. The sheet computes slope, efficiency and R².",
        "eff_min": "Minimum efficiency [%]", "eff_max": "Maximum efficiency [%]",
        "r2_min": "Minimum R²", "fold": "Dilution fold",
        "sources": "Notes and sources",
        "gene": "Gene", "acc": "Accession", "pair": "Pair", "F": "Forward primer",
        "R": "Reverse primer", "P": "Probe", "amp": "Amplicon [bp]",
        "pred": "Predicted melt Tm [°C]", "rec": "Recommended in silico", "yes": "yes",
        "no": "no — see the issues in the report",
        "curve": "Standard curve",
        "cols": ["Point", "Dilution", "Relative quantity", "log10(quantity)"],
        "cq": "Cq", "mean": "Mean Cq", "sd": "SD",
        "slope": "Slope", "icpt": "Intercept", "r2": "R²",
        "eff": "Efficiency", "eff_ok": "Efficiency in range", "r2_ok": "R² ≥ threshold",
        "controls": "Controls", "ntc": "NTC — Cq", "rt": "−RT — Cq",
        "peaks": "Melt curve — number of peaks", "tm": "Measured Tm [°C]",
        "dtm": "Difference from predicted [°C]", "status": "Assessment",
        "ntc_ok": "NTC without product", "rt_ok": "−RT without product",
        "peak_ok": "Single peak", "overall": "Validation result",
        "OK": "OK", "BAD": "OUT OF RANGE", "CHECK": "CHECK", "PASS": "PASSED",
        "none": "none",
        "sum_cols": ["Gene", "Pair", "Amplicon [bp]", "Predicted Tm [°C]", "Slope",
                     "Efficiency", "R²", "Efficiency OK", "R² OK", "Single peak", "NTC", "−RT",
                     "Result"],
        "inputs": "Yellow cells — to fill in.",
        "rt_hint": "Product in −RT: compare its Cq with the Cq of the RT sample (gDNA).",
        "ntc_hint": "Product in NTC: check the Tm (primer dimers melt lower) and the reagents.",
    },
}


def _pick_pairs(d: dict, which: str) -> List[dict]:
    pairs = d.get("pairs") or []
    if which == "recommended":
        return [p for p in pairs if p.get("recommended")]
    if which == "all":
        return list(pairs)
    best = next((p for p in pairs if p.get("recommended")), None)
    return [best or pairs[0]] if pairs else []


def validation_pairs(items: List[dict], which: str = "best") -> List[dict]:
    """The pairs to validate, taken from the gene results (primers.json)."""
    out = []
    for d in items:
        sym = d.get("symbol") or d.get("query") or "gen"
        chosen = _pick_pairs(d, which)
        many = len(chosen) > 1
        for p in chosen:
            tag = f"{sym}_{p.get('rank')}" if many else sym
            if p.get("user_pair") and p.get("user_name"):
                tag = str(p["user_name"]).replace(" ", "_").replace("#", "")
            peaks = p.get("melt_peaks") or []
            out.append({"gene": sym, "tag": tag, "acc": d.get("main_accession", ""),
                        "F": p.get("left_seq") or "", "R": p.get("right_seq") or "",
                        "P": p.get("probe_seq") or "", "amp": p.get("product_size") or "",
                        "pred_tm": p.get("melt_tm"), "pred_peaks": len(peaks),
                        "recommended": bool(p.get("recommended"))})
    return out


def _sheet_name(tag: str, taken: set) -> str:
    base = re.sub(r"[\[\]:*?/\\']", "_", tag)[:28] or "para"
    name, i = base, 2
    while name.lower() in taken:
        name = f"{base[:26]}_{i}"
        i += 1
    taken.add(name.lower())
    return name


def write_worksheet(pairs: List[dict], path: str, english: bool = False, points: int = 5,
                    reps: int = 3) -> str:
    """Writing the validation sheet: .xlsx (with formulas) or .csv (a template
    without them)."""
    t = T["en" if english else "pl"]
    if path.lower().endswith(".xlsx"):
        try:
            import openpyxl  # noqa: F401
        except ImportError:
            path = os.path.splitext(path)[0] + ".csv"
        else:
            _write_xlsx(pairs, path, t, english, points, reps)
            return path
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow([t["gene"], t["pair"], t["F"], t["R"], t["P"], t["amp"], t["pred"],
                    t["cols"][0], t["cols"][2], t["cq"] + " #", t["cq"]])
        for p in pairs:
            base = [p["gene"], p["tag"], p["F"], p["R"], p["P"], p["amp"],
                    "" if p["pred_tm"] is None else p["pred_tm"]]
            for i in range(points):
                for r in range(reps):
                    w.writerow(base + [i + 1, f"{FOLD ** -i:g}", r + 1, ""])
            for ctl in ("NTC", "−RT"):
                for r in range(reps):
                    w.writerow(base + [ctl, "", r + 1, ""])
        w.writerow([])
        for s in (SOURCES_EN if english else SOURCES_PL):
            w.writerow([s])
    return path


def _write_xlsx(pairs, path, t, english, points, reps):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter as col
    from openpyxl.formatting.rule import FormulaRule

    head_fill = PatternFill("solid", fgColor="5B34C4")
    in_fill = PatternFill("solid", fgColor="FFF2B3")
    bold = Font(bold=True)
    white = Font(bold=True, color="FFFFFF")
    ok_fill = PatternFill("solid", fgColor="C8F0D2")
    bad_fill = PatternFill("solid", fgColor="F8D0D0")
    OK, BAD, CHECK, PASS = t["OK"], t["BAD"], t["CHECK"], t["PASS"]

    wb = Workbook()
    crit = wb.active
    crit.title = t["criteria"]
    crit["A1"] = t["title"]
    crit["A1"].font = Font(bold=True, size=14)
    crit["A2"] = t["how"]
    crit["A2"].alignment = Alignment(wrap_text=True, vertical="top")
    crit.merge_cells("A2:D2")
    crit.row_dimensions[2].height = 64
    for r, (k, v) in enumerate((("eff_min", EFF_MIN), ("eff_max", EFF_MAX),
                                ("r2_min", R2_MIN), ("fold", FOLD)), start=4):
        crit.cell(row=r, column=1, value=t[k])
        c = crit.cell(row=r, column=2, value=v)
        c.fill = in_fill
    crit.cell(row=9, column=1, value=t["sources"]).font = bold
    for i, s in enumerate(SOURCES_EN if english else SOURCES_PL):
        c = crit.cell(row=10 + i, column=1, value=s)
        c.alignment = Alignment(wrap_text=True, vertical="top")
        crit.merge_cells(start_row=10 + i, start_column=1, end_row=10 + i, end_column=4)
        crit.row_dimensions[10 + i].height = 48
    crit.cell(row=15, column=1, value=t["inputs"]).fill = in_fill
    crit.column_dimensions["A"].width = 34
    crit.column_dimensions["B"].width = 12
    crit.column_dimensions["C"].width = 30
    crit.column_dimensions["D"].width = 30
    cq = f"'{t['criteria']}'!"
    EMIN, EMAX, R2M, FLD = cq + "$B$4", cq + "$B$5", cq + "$B$6", cq + "$B$7"

    summ = wb.create_sheet(t["summary"], 1)
    summ.append(t["sum_cols"])
    for c in summ[1]:
        c.font, c.fill = white, head_fill
    taken = {t["criteria"].lower(), t["summary"].lower()}
    rc = col(4 + reps)            # the mean-Cq column
    for p in pairs:
        name = _sheet_name(p["tag"], taken)
        ws = wb.create_sheet(name)
        ws["A1"] = f"{t['title']} — {p['tag']}"
        ws["A1"].font = Font(bold=True, size=13)
        info = [(t["gene"], p["gene"]), (t["acc"], p["acc"]), (t["F"], p["F"]),
                (t["R"], p["R"]), (t["P"], p["P"] or "—"), (t["amp"], p["amp"]),
                (t["pred"], "" if p["pred_tm"] is None else p["pred_tm"]),
                (t["rec"], t["yes"] if p["recommended"] else t["no"])]
        for i, (k, v) in enumerate(info, start=2):
            ws.cell(row=i, column=1, value=k).font = bold
            ws.cell(row=i, column=2, value=v)
        pred = "$B$8"
        r0 = 11
        ws.cell(row=r0 - 1, column=1, value=t["curve"]).font = Font(bold=True, size=12)
        heads = t["cols"] + [f"{t['cq']} {j + 1}" for j in range(reps)] + [t["mean"], t["sd"]]
        for j, h in enumerate(heads, start=1):
            c = ws.cell(row=r0, column=j, value=h)
            c.font, c.fill = white, head_fill
        first, last = r0 + 1, r0 + points
        cq0, cq1 = col(5), col(4 + reps)
        for i in range(points):
            r = first + i
            ws.cell(row=r, column=1, value=i + 1)
            ws.cell(row=r, column=2, value=f"={FLD}^{i}").number_format = "0"
            ws.cell(row=r, column=3, value=f"=1/B{r}").number_format = "0.00000"
            ws.cell(row=r, column=4, value=f"=LOG10(C{r})").number_format = "0.00"
            for j in range(reps):
                ws.cell(row=r, column=5 + j).fill = in_fill
            rng = f"{cq0}{r}:{cq1}{r}"
            ws.cell(row=r, column=5 + reps,
                    value=f'=IF(COUNT({rng})=0,"",AVERAGE({rng}))').number_format = "0.00"
            ws.cell(row=r, column=6 + reps,
                    value=f'=IF(COUNT({rng})<2,"",STDEV({rng}))').number_format = "0.00"
        ys, xs = f"{rc}{first}:{rc}{last}", f"D{first}:D{last}"
        s = last + 2
        enough = f"COUNT({ys})>=3"
        calc = [(t["slope"], f'=IF({enough},SLOPE({ys},{xs}),"")', "0.000"),
                (t["icpt"], f'=IF({enough},INTERCEPT({ys},{xs}),"")', "0.00"),
                (t["r2"], f'=IF({enough},RSQ({ys},{xs}),"")', "0.0000"),
                (t["eff"], f'=IF(B{s}="","",10^(-1/B{s})-1)', "0.0%"),
                (t["eff_ok"], f'=IF(B{s + 3}="","",IF(AND(B{s + 3}*100>={EMIN},'
                              f'B{s + 3}*100<={EMAX}),"{OK}","{BAD}"))', None),
                (t["r2_ok"], f'=IF(B{s + 2}="","",IF(B{s + 2}>={R2M},"{OK}","{BAD}"))', None)]
        for i, (k, f, fmt) in enumerate(calc):
            ws.cell(row=s + i, column=1, value=k).font = bold
            c = ws.cell(row=s + i, column=2, value=f)
            if fmt:
                c.number_format = fmt
        c0 = s + len(calc) + 1
        ws.cell(row=c0, column=1, value=t["controls"]).font = Font(bold=True, size=12)
        rows = {}
        for i, key in enumerate(("ntc", "rt")):
            r = c0 + 1 + i
            rows[key] = r
            ws.cell(row=r, column=1, value=t[key]).font = bold
            for j in range(reps):
                ws.cell(row=r, column=2 + j).fill = in_fill
        rp, rt_ = c0 + 3, c0 + 4
        ws.cell(row=rp, column=1, value=t["peaks"]).font = bold
        ws.cell(row=rp, column=2).fill = in_fill
        ws.cell(row=rt_, column=1, value=t["tm"]).font = bold
        ws.cell(row=rt_, column=2).fill = in_fill
        ws.cell(row=rt_ + 1, column=1, value=t["dtm"]).font = bold
        ws.cell(row=rt_ + 1, column=2,
                value=f'=IF(OR(B{rt_}="",{pred}=""),"",B{rt_}-{pred})').number_format = "0.0"
        a0 = rt_ + 3
        ws.cell(row=a0 - 1, column=1, value=t["status"]).font = Font(bold=True, size=12)
        last_c = col(1 + reps)

        def ctl(r):
            rng = f"B{r}:{last_c}{r}"
            return f'=IF(COUNTA({rng})=0,"",IF(COUNT({rng})=0,"{OK}","{CHECK}"))'
        status = [(t["eff_ok"], f"=B{s + 4}"), (t["r2_ok"], f"=B{s + 5}"),
                  (t["peak_ok"], f'=IF(B{rp}="","",IF(B{rp}=1,"{OK}","{CHECK}"))'),
                  (t["ntc_ok"], ctl(rows["ntc"])), (t["rt_ok"], ctl(rows["rt"]))]
        for i, (k, f) in enumerate(status):
            ws.cell(row=a0 + i, column=1, value=k).font = bold
            ws.cell(row=a0 + i, column=2, value=f)
        sr = f"B{a0}:B{a0 + len(status) - 1}"
        ro = a0 + len(status)
        ws.cell(row=ro, column=1, value=t["overall"]).font = Font(bold=True, size=12)
        ws.cell(row=ro, column=2,
                value=f'=IF(COUNTIF({sr},"")>0,"",IF(COUNTIF({sr},"{OK}")={len(status)},'
                      f'"{PASS}","{CHECK}"))').font = bold
        ws.cell(row=ro + 2, column=1, value=t["ntc_hint"]).font = Font(italic=True)
        ws.cell(row=ro + 3, column=1, value=t["rt_hint"]).font = Font(italic=True)
        rule_rng = f"B{a0}:B{ro}"
        ws.conditional_formatting.add(rule_rng, FormulaRule(
            formula=[f'OR(B{a0}="{OK}",B{a0}="{PASS}")'], fill=ok_fill))
        ws.conditional_formatting.add(rule_rng, FormulaRule(
            formula=[f'OR(B{a0}="{BAD}",B{a0}="{CHECK}")'], fill=bad_fill))
        ws.column_dimensions["A"].width = 34
        ws.column_dimensions["B"].width = 34
        for j in range(3, 7 + reps):
            ws.column_dimensions[col(j)].width = 13
        # podsumowanie
        q = f"'{name}'!"
        summ.append([p["gene"], p["tag"], p["amp"], "" if p["pred_tm"] is None else p["pred_tm"],
                     f"={q}B{s}", f"={q}B{s + 3}", f"={q}B{s + 2}", f"={q}B{a0}",
                     f"={q}B{a0 + 1}", f"={q}B{a0 + 2}", f"={q}B{a0 + 3}", f"={q}B{a0 + 4}",
                     f"={q}B{ro}"])
        rr = summ.max_row
        summ.cell(row=rr, column=5).number_format = "0.000"
        summ.cell(row=rr, column=6).number_format = "0.0%"
        summ.cell(row=rr, column=7).number_format = "0.0000"
    n = summ.max_row
    if n >= 2:
        rng = f"H2:M{n}"
        summ.conditional_formatting.add(rng, FormulaRule(
            formula=[f'OR(H2="{OK}",H2="{PASS}")'], fill=ok_fill))
        summ.conditional_formatting.add(rng, FormulaRule(
            formula=[f'OR(H2="{BAD}",H2="{CHECK}")'], fill=bad_fill))
    for j, w in enumerate((12, 16, 13, 17, 11, 11, 9, 14, 10, 11, 9, 9, 13), start=1):
        summ.column_dimensions[col(j)].width = w
    summ.freeze_panes = "A2"
    wb.active = 1
    wb.save(path)
