# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""
gyracore_primer/assays/order.py — the oligonucleotide order sheet (primers and
probes).

From the project results (the genes' primers.json) it builds a table ready to
paste into an order form: name, 5′→3′ sequence, length, type, synthesis scale,
purification and probe modifications — both on their own (any supplier) and in
IDT notation (e.g. /56-FAM/.../ZEN/.../3IABkFQ/). Modification codes differ
between suppliers: check them in your supplier's form before ordering.
"""

import csv
import os
from typing import List

DYES = ["FAM", "HEX", "Cy5"]
QUENCHERS = ["BHQ-1", "BHQ-2", "Iowa Black FQ", "ZEN + Iowa Black FQ", "Iowa Black RQ"]
SCALES = ["25 nmol", "100 nmol", "250 nmol"]
PURIF_PRIMER = ["odsalanie", "HPLC"]
PURIF_PROBE = ["HPLC", "odsalanie"]

# modification notation in the IDT ordering system
IDT_5P = {"FAM": "/56-FAM/", "HEX": "/5HEX/", "Cy5": "/5Cy5/"}
IDT_3P = {"BHQ-1": "/3BHQ_1/", "BHQ-2": "/3BHQ_2/", "Iowa Black FQ": "/3IABkFQ/",
          "ZEN + Iowa Black FQ": "/3IABkFQ/", "Iowa Black RQ": "/3IAbRQSp/"}
IDT_SCALE = {"25 nmol": "25nm", "100 nmol": "100nm", "250 nmol": "250nm"}
IDT_PURIF = {"odsalanie": "STD", "desalting": "STD", "HPLC": "HPLC"}

COLUMNS = ["Nazwa", "Sekwencja 5′→3′", "Długość [nt]", "Rodzaj", "Modyfikacja 5′",
           "Modyfikacja wewnętrzna", "Modyfikacja 3′", "Skala", "Oczyszczanie",
           "Zapis IDT", "Gen", "Akcesja", "Amplikon [bp]", "Tm [°C]", "Uwagi"]
COLUMNS_EN = ["Name", "Sequence 5′→3′", "Length [nt]", "Type", "5′ modification",
              "Internal modification", "3′ modification", "Scale", "Purification",
              "IDT notation", "Gene", "Accession", "Amplicon [bp]", "Tm [°C]", "Notes"]


def _pick_pairs(d: dict, which: str) -> List[dict]:
    pairs = d.get("pairs") or []
    if which == "recommended":
        return [p for p in pairs if p.get("recommended")]
    if which == "all":
        return list(pairs)
    best = next((p for p in pairs if p.get("recommended")), None)
    return [best or pairs[0]] if pairs else []


def _idt_probe(seq: str, dye: str, quencher: str) -> str:
    """A probe in IDT notation; ZEN — the internal quencher after the 9th base."""
    p5, p3 = IDT_5P.get(dye, ""), IDT_3P.get(quencher, "")
    if quencher.startswith("ZEN") and len(seq) > 12:
        return f"{p5}{seq[:9]}/ZEN/{seq[9:]}{p3}"
    return f"{p5}{seq}{p3}"


def order_rows(items: List[dict], which: str = "best", dye: str = "FAM",
               quencher: str = "BHQ-1", scale: str = "25 nmol",
               purif_primer: str = "odsalanie", purif_probe: str = "HPLC") -> List[list]:
    """The sheet rows (without the header). items — gene dicts (primers.json)."""
    rows: List[list] = []
    for d in items:
        sym = d.get("symbol") or d.get("query") or "gen"
        acc = d.get("main_accession", "")
        chosen = _pick_pairs(d, which)
        many = len(chosen) > 1
        for p in chosen:
            tag = f"{sym}_{p.get('rank')}" if many else sym
            if p.get("user_pair") and p.get("user_name"):
                tag = str(p["user_name"]).replace(" ", "_").replace("#", "")
            note = ("rekomendowana" if p.get("recommended") else
                    "NIE rekomendowana — sprawdź uwagi w raporcie")
            amp = p.get("product_size") or ""
            for kind, seq, tm in (("starter F", p.get("left_seq"), p.get("left_tm")),
                                  ("starter R", p.get("right_seq"), p.get("right_tm"))):
                suffix = "F" if kind.endswith("F") else "R"
                rows.append([f"{tag}_{suffix}", seq, len(seq or ""), kind, "", "", "", scale,
                             purif_primer, seq, sym, acc, amp, tm, note])
            if p.get("probe_seq"):
                ps = p["probe_seq"]
                if p.get("probe_type") == "mgb":
                    # sonda MGB: wygaszacz niefluorescencyjny z MGB na 3′ (Thermo Fisher)
                    rows.append([f"{tag}_P", ps, len(ps), "sonda TaqMan MGB", dye, "", "MGB-NFQ",
                                 scale, purif_probe, "MGB-NFQ — zamów jako TaqMan MGB Probe",
                                 sym, acc, amp, p.get("probe_tm"),
                                 note + "; Tm bez MGB — Tm z MGB z kalkulatora producenta"])
                    continue
                q = quencher
                if p.get("probe_type") == "dq" and not q.startswith("ZEN"):
                    q = "ZEN + Iowa Black FQ"        # probe designed as double-quenched
                internal = "ZEN (po 9. nt)" if q.startswith("ZEN") else ""
                q3 = "Iowa Black FQ" if q.startswith("ZEN") else q
                rows.append([f"{tag}_P", ps, len(ps), "sonda (TaqMan)", dye, internal, q3, scale,
                             purif_probe, _idt_probe(ps, dye, q), sym, acc, amp,
                             p.get("probe_tm"), note])
    return rows


def idt_bulk_lines(rows: List[list]) -> List[str]:
    """Linie do wklejenia w „bulk input” IDT: nazwa, sekwencja, skala, oczyszczanie."""
    out = []
    for r in rows:
        out.append("\t".join([str(r[0]), str(r[9]), IDT_SCALE.get(r[7], r[7]),
                              IDT_PURIF.get(r[8], r[8])]))
    return out


EN_VOCAB = {"starter F": "forward primer", "starter R": "reverse primer",
            "sonda (TaqMan)": "probe (TaqMan)", "odsalanie": "desalting",
            "sonda TaqMan MGB": "TaqMan MGB probe",
            "Tm bez MGB — Tm z MGB z kalkulatora producenta":
                "Tm without MGB — Tm with MGB from the manufacturer's calculator",
            "MGB-NFQ — zamów jako TaqMan MGB Probe": "MGB-NFQ — order as a TaqMan MGB Probe",
            "ZEN (po 9. nt)": "ZEN (after nt 9)", "rekomendowana": "recommended",
            "NIE rekomendowana — sprawdź uwagi w raporcie":
                "NOT recommended — see the issues in the report"}


def write_order(rows: List[list], path: str, english: bool = False) -> str:
    """Writing the sheet: .xlsx (the "Order" + "IDT bulk" sheets) or .csv."""
    head = COLUMNS_EN if english else COLUMNS
    if english:
        def en(c):
            if not isinstance(c, str):
                return c
            return "; ".join(EN_VOCAB.get(x, x) for x in c.split("; "))
        rows = [[en(c) for c in r] for r in rows]
    if path.lower().endswith(".xlsx"):
        try:
            from openpyxl import Workbook
            from openpyxl.styles import Font, PatternFill
        except ImportError:
            path = os.path.splitext(path)[0] + ".csv"
        else:
            wb = Workbook()
            ws = wb.active
            ws.title = "Order" if english else "Zamówienie"
            ws.append(head)
            for c in ws[1]:
                c.font = Font(bold=True, color="FFFFFF")
                c.fill = PatternFill("solid", fgColor="5B34C4")
            for r in rows:
                ws.append(r)
            for col, w in zip("ABCDEFGHIJKLMNO", (18, 34, 9, 14, 12, 16, 15, 10, 13, 46, 10, 15,
                                                  11, 8, 34)):
                ws.column_dimensions[col].width = w
            ws.freeze_panes = "A2"
            ws2 = wb.create_sheet("IDT bulk")
            for line in idt_bulk_lines(rows):
                ws2.append(line.split("\t"))
            ws2.column_dimensions["A"].width = 18
            ws2.column_dimensions["B"].width = 50
            note = ("Codes of probe modifications differ between suppliers — check them in the "
                    "supplier's order form." if english else
                    "Kody modyfikacji sond różnią się między dostawcami — sprawdź je "
                    "w formularzu zamówienia dostawcy.")
            ws.cell(row=len(rows) + 3, column=1, value=note).font = Font(italic=True)
            wb.save(path)
            return path
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(head)
        w.writerows(rows)
    return path
