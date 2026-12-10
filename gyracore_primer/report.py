# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""
gyracore_primer/report.py — the GyraCore Primer Design reports (HTML + PDF).

The only source is the primers.json of every gene (gene_to_dict in
engine/design.py), so a report can be rebuilt without the computing engine,
without BLAST and without a network.
"""

import base64
import datetime
import html
import json
import math
import os
import re
from typing import Dict, List, Optional

from gyracore_primer.version import APP_NAME, VERSION as APP_VERSION   # noqa: E402
from gyracore_primer import i18n
from gyracore_primer.i18n import L, tr

from .paths import ASSETS          # noqa: E402  (folder programu)


def asset(name: str) -> str:
    return os.path.join(ASSETS, name)


def _b64(path: str) -> str:
    try:
        with open(path, "rb") as fh:
            return "data:image/png;base64," + base64.b64encode(fh.read()).decode("ascii")
    except OSError:
        return ""


esc = lambda x: html.escape("" if x is None else str(x))      # noqa: E731


def strategy_label(mode: str, fallback: str = "") -> str:
    """The name of the design strategy from its type (regardless of the text
    stored in older results, e.g. "Wersja 1 — pan-izoformowa")."""
    return {"pan": L("Pan-izoformowa — łączna ekspresja genu",
                     "Pan-isoform — total gene expression"),
            "main": L("Wariant główny — MANE Select, starter na złączu E-E",
                      "Main variant — MANE Select, primer on the E-E junction")}.get(
        mode or "", fallback)


DNA_LABEL = ("Cel DNA — region genomu, specyficzność na genomie",
             "DNA target — genomic region, specificity on the genome")


def gene_label(d: dict) -> str:
    """The description of a gene's strategy; for a DNA target — "DNA target"."""
    if (d or {}).get("target_kind") == "dna":
        return L(*DNA_LABEL)
    return strategy_label((d or {}).get("mode"), (d or {}).get("mode_label", ""))


def _loc(d: dict) -> dict:
    """A copy of the gene/run data with the text fields in the current language."""
    if not isinstance(d, dict):
        return d
    d = dict(d)
    d["mode_label"] = gene_label(d)
    if i18n.LANG != "en":
        return d
    if d.get("methods_en"):
        d["methods"] = d["methods_en"]
    for k in ("note", "source", "main_label", "profile"):
        if isinstance(d.get(k), str):
            d[k] = tr(d[k])
    if d.get("pairs"):
        d["pairs"] = [dict(p, spec_text=tr(p.get("spec_text", "")),
                           gdna_text=tr(p.get("gdna_text", ""))) for p in d["pairs"]]
    if d.get("transcripts"):
        d["transcripts"] = [dict(t, type=tr(t.get("type", ""))) for t in d["transcripts"]]
    if d.get("references"):
        d["references"] = [[t, tr(r)] for t, r in d["references"]]
    return d


def _fmt_prob(x) -> str:
    return "—" if x is None else f"{x:.2f}"


def _state(p: dict) -> str:
    return "ok" if p.get("recommended") else ("warn" if p.get("spec_ok") else "bad")


def _chip(text: str, cls: str) -> str:
    return f'<span class="chip {cls}">{esc(text)}</span>'


def st_label(status: str) -> str:
    """A technical status -> a label for a human."""
    s = status or ""
    if s == "ok":
        return "ok"
    if s.startswith("offtarget:"):
        return f"off-target: {s.split(':', 1)[1]}"
    if s.startswith("gDNA:"):
        return L("produkt z gDNA: ", "gDNA product: ") + s.split(':', 1)[1]
    if s.startswith("host:"):
        return L("produkt u gospodarza: ", "product in the host: ") + s.split(':', 1)[1]
    if s.startswith("snp3:"):
        return L("SNP przy końcu 3′: ", "SNP near the 3′ end: ") + s.split(":", 1)[1]
    if s.startswith("snp?:"):
        return L("warianty o nieznanej częstości: ",
                 "variants of unknown frequency: ") + s.split(":", 1)[1]
    if s.startswith("snp:"):
        return L("SNP dalej od 3′: ", "SNP away from 3′: ") + s.split(":", 1)[1]
    if s.startswith("not_checked:"):
        why = s.split(":", 1)[1]
        return L("nie sprawdzono (", "not checked (") + {
            "sieć": L("brak sieci", "no network"), "mapowanie": L("brak mapowania", "not mapped"),
            "gen": L("gen nieznany w Ensembl", "gene not in Ensembl"),
            "brak danych": L("brak danych o wariantach dla gatunku",
                             "no variant data for the species"),
            "region": L("Ensembl odrzucił zapytanie o ten region",
                        "Ensembl refused the query for this region")}.get(why, why) + ")"
    if s.startswith("not_run"):
        return L("nie sprawdzano", "not checked") + (L(" (poza top)", " (outside top)")
                                                     if "poza top" in s else "")
    if s.startswith("skipped_no_blastn"):
        return L("brak blastn", "no blastn")
    if s == "timeout":
        return L("przekroczony czas", "timed out")
    if s.startswith("blastn_error"):
        return L("błąd BLAST", "BLAST error")
    return s.replace("_", " ")


UMELT_URL = "https://www.dna-utah.org/umelt/"
MELT_FLAG = 10.0


MELT_SECOND = 0.25         # a second peak ≥ 25 % of the main one's height = a risk of two peaks


def melt_text(p: dict):
    """Opis przewidzianej krzywej topnienia (model Polanda–Scheragi, engine/melt.py)."""
    peaks = p.get("melt_peaks") or []
    tm = p.get("melt_tm")
    big = [x for x in peaks[1:] if x.get("h", 0) >= MELT_SECOND]
    small = [x for x in peaks[1:] if x.get("h", 0) < MELT_SECOND]
    if big:
        ts = ", ".join(f"{x['t']} °C" for x in big)
        return (L(f"model: szczyt główny {tm} °C i drugi pik {ts} — RYZYKO dwóch pików "
                  "(dwie domeny topnienia); w krzywej HRM może to wyglądać jak drugi produkt",
                  f"model: main peak {tm} °C and a second peak {ts} — RISK of two peaks (two "
                  "melting domains); in an HRM curve it may look like a second product"), "warn")
    txt = L(f"model: jeden pik, Tm ≈ {tm} °C", f"model: a single peak, Tm ≈ {tm} °C")
    if small:
        txt += L(f" (małe ramię przy {small[0]['t']} °C — wcześniejsze topnienie fragmentu)",
                 f" (small shoulder at {small[0]['t']} °C — earlier melting of a segment)")
    return txt, "ok"


def melt_svg(p: dict) -> str:
    """The −dθ/dT plot (the predicted melt curve) and the melting map of the
    amplicon as SVG with a tooltip on hover."""
    curve = p.get("melt_curve") or []
    if len(curve) < 5:
        return ""
    W, H, x0, x1, y0, y1 = 600, 176, 40, 588, 22, 146
    t_lo, t_hi = curve[0][0], curve[-1][0]
    span = max(1e-6, t_hi - t_lo)
    X = lambda t: x0 + (t - t_lo) / span * (x1 - x0)          # noqa: E731
    Y = lambda v: y1 - max(0.0, v) * (y1 - y0)                 # noqa: E731
    pts = " ".join(f"{X(t):.1f},{Y(v):.1f}" for t, v in curve)
    area = f"{X(t_lo):.1f},{y1} " + pts + f" {X(t_hi):.1f},{y1}"
    grid = []
    first = int(t_lo // 5 + 1) * 5
    for t in range(first, int(t_hi) + 1, 5):
        grid.append(f'<line x1="{X(t):.1f}" y1="{y0}" x2="{X(t):.1f}" y2="{y1}" class="mg"/>'
                    f'<text x="{X(t):.1f}" y="{y1 + 16}" class="mt" text-anchor="middle">{t}</text>')
    marks = []
    for k, pk in enumerate((p.get("melt_peaks") or [])[:3]):
        if k and pk.get("h", 0) < 0.08:
            continue
        cx, cy = X(pk["t"]), Y(pk["h"])
        marks.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="4" class="mp"/>'
                     f'<text x="{cx:.1f}" y="{cy - 9:.1f}" class="ml" text-anchor="middle">'
                     f'{pk["t"]} °C</text>')
    data = ";".join(f"{t},{v}" for t, v in curve)
    svg1 = (f'<svg class="melt" viewBox="0 0 {W} {H}" data-pts="{data}" data-x0="{x0}" '
            f'data-x1="{x1}" data-y0="{y0}" data-y1="{y1}" role="img" '
            f'aria-label="{L("Przewidziana krzywa topnienia", "Predicted melt curve")}">'
            + "".join(grid)
            + f'<line x1="{x0}" y1="{y1}" x2="{x1}" y2="{y1}" class="ma"/>'
            f'<polygon points="{area}" class="mfill"/><polyline points="{pts}" class="mline"/>'
            + "".join(marks)
            + f'<text x="{x1}" y="{H - 2}" class="mt" text-anchor="end">°C</text>'
            f'<text x="{x0}" y="12" class="mt">−dF/dT</text>'
            f'<line class="mx" x1="0" y1="{y0}" x2="0" y2="{y1}" visibility="hidden"/></svg>')
    # the melting map: the T50 of every amplicon position
    mp = [v for v in (p.get("melt_map") or [])]
    svg2 = ""
    vals = [v for v in mp if v is not None]
    if len(vals) >= 10:
        W2, H2, a0, a1, b0, b1 = 600, 120, 40, 588, 14, 92
        lo, hi = math.floor(min(vals)) - 1, math.ceil(max(vals)) + 1
        n = len(mp)
        Xp = lambda i: a0 + i / max(1, n - 1) * (a1 - a0)                      # noqa: E731
        Yp = lambda v: b1 - (v - lo) / max(1e-6, hi - lo) * (b1 - b0)          # noqa: E731
        segs, cur = [], []
        for i, v in enumerate(mp):
            if v is None:
                if cur:
                    segs.append(cur)
                cur = []
            else:
                cur.append(f"{Xp(i):.1f},{Yp(v):.1f}")
        if cur:
            segs.append(cur)
        lines = "".join(f'<polyline points="{" ".join(sg)}" class="mline"/>' for sg in segs)
        data2 = ";".join(f"{i + 1},{v}" for i, v in enumerate(mp) if v is not None)
        svg2 = (f'<svg class="melt" viewBox="0 0 {W2} {H2}" data-pts="{data2}" data-kind="map" '
                f'data-x0="{a0}" data-x1="{a1}" data-y0="{b0}" data-y1="{b1}" '
                f'data-lo="{lo}" data-hi="{hi}" role="img" '
                f'aria-label="{L("Mapa topnienia", "Melting map")}">'
                f'<line x1="{a0}" y1="{b1}" x2="{a1}" y2="{b1}" class="ma"/>'
                f'<line x1="{a0}" y1="{b0}" x2="{a1}" y2="{b0}" class="mg"/>'
                f'<text x="{a0 - 4}" y="{b0 + 4}" class="mt" text-anchor="end">{hi}</text>'
                f'<text x="{a0 - 4}" y="{b1 + 4}" class="mt" text-anchor="end">{lo}</text>'
                + lines
                + f'<text x="{a0}" y="{H2 - 6}" class="mt">1</text>'
                f'<text x="{a1}" y="{H2 - 6}" class="mt" text-anchor="end">{n} bp</text>'
                f'<text x="{(a0 + a1) / 2:.0f}" y="{H2 - 6}" class="mt" text-anchor="middle">'
                f'{L("pozycja w amplikonie", "position in the amplicon")}</text>'
                f'<line class="mx" x1="0" y1="{b0}" x2="0" y2="{b1}" visibility="hidden"/></svg>')
    cap1 = L("Przewidziana krzywa topnienia (−dF/dT, znormalizowana). Liczy się liczba i rozstaw "
             "pików; położenie zależy od buforu i barwnika (±2–3 °C).",
             "Predicted melt curve (−dF/dT, normalised). What matters is the number and spacing "
             "of peaks; the position depends on buffer and dye (±2–3 °C).")
    cap2 = L("Mapa topnienia: temperatura [°C], w której dana pozycja amplikonu jest w 50 % "
             "otwarta — odcinki niżej topnieją wcześniej (domeny).",
             "Melting map: temperature [°C] at which each amplicon position is 50 % open — "
             "lower stretches melt earlier (domains).")
    return (f'<div class="meltbox">{svg1}<div class="muted small">{cap1}</div>'
            + (f'{svg2}<div class="muted small">{cap2}</div>' if svg2 else "")
            + '<div class="mtip" hidden></div></div>')


def assay_texts(p: dict, lab: dict) -> dict:
    """The descriptions of the assay checks (SNPs, the amplicon structure, the
    melting domains, the probe) — shared by the HTML, the PDF and the program
    window. Returns {key: (text, state)}."""
    out = {}
    sn = p.get("snp_status") or "not_run"
    out["snp"] = (st_label(sn) + (" — " + "; ".join(p.get("snps") or []) if p.get("snps") else ""),
                  "ok" if sn == "ok" else ("bad" if sn.startswith("snp3") else "warn"))
    dg = p.get("amp_dg")
    if dg is None:
        out["struct"] = (L("nie liczono (brak ViennaRNA)", "not calculated (no ViennaRNA)"),
                         "warn")
    else:
        sf, sr = p.get("amp_site_f") or 0.0, p.get("amp_site_r") or 0.0
        out["struct"] = (L(f"ΔG {dg} kcal/mol w {lab.get('ta', 60)} °C · miejsca wiązania "
                           f"sparowane w strukturze: F {sf:.0%}, R {sr:.0%}",
                           f"ΔG {dg} kcal/mol at {lab.get('ta', 60)} °C · binding sites paired "
                           f"in the structure: F {sf:.0%}, R {sr:.0%}"),
                         "warn" if max(sf, sr) >= 0.5 else "ok")
    md = p.get("melt_delta")
    tm = p.get("product_tm")
    head = L(f"Tm produktu ≈ {tm} °C", f"product Tm ≈ {tm} °C") if tm else ""
    if p.get("melt_tm") is not None:
        out["melt"] = melt_text(p)
    elif md is None:
        out["melt"] = ((head + " · " if head else "") + L(
            "amplikon < 100 bp — zwykle jedna domena topnienia",
            "amplicon < 100 bp — usually one melting domain"), "ok")
    else:
        risk = md >= MELT_FLAG
        out["melt"] = ((head + " · " if head else "") + L(
            f"odcinki GC {p.get('melt_gc_a')} % / {p.get('melt_gc_b')} % → ΔTm ≈ {md} °C "
            + ("— RYZYKO dwóch pików" if risk else "— jeden pik prawdopodobny"),
            f"segments GC {p.get('melt_gc_a')} % / {p.get('melt_gc_b')} % → ΔTm ≈ {md} °C "
            + ("— RISK of two peaks" if risk else "— a single peak is likely")),
            "warn" if risk else "ok")
    if p.get("probe_seq"):
        kind = {"mgb": L("MGB — Tm bez MGB; Tm z MGB oblicz w kalkulatorze producenta",
                         "MGB — Tm without MGB; compute the Tm with MGB in the manufacturer's "
                         "calculator"),
                "dq": L("podwójnie wygaszana (wygaszacz wewnętrzny 9 nt od 5′)",
                        "double-quenched (internal quencher 9 nt from 5′)")}.get(
            p.get("probe_type") or "standard")
        out["probe"] = (f"{p['probe_seq']} · {p.get('probe_len', len(p['probe_seq']))} nt · "
                        f"Tm {p.get('probe_tm')} °C · GC {p.get('probe_gc')} %"
                        + (f" · {kind}" if kind else ""), "ok")
    return out


def _status_chip(status: str, bad_prefix: str) -> str:
    cls = "ok" if status == "ok" else ("bad" if status.startswith(bad_prefix) else "warn")
    return f'<span class="chip {cls}" title="{esc(status)}">{esc(st_label(status))}</span>'


def _jk_chip(p: dict) -> str:
    jk = p.get("junction_kind")
    if jk == "EEJ":
        return _chip(f"EEJ {p.get('eej_primer', '')} · {p.get('junction_1based', '')}", "info")
    if jk == "intron":
        return _chip(f"intron · {p.get('junction_1based', '')}", "warn")
    return _chip(L("brak ochrony gDNA", "no gDNA protection"), "bad")


# ══════════════════════════════════════════════════════════════════════════════
#  HTML
# ══════════════════════════════════════════════════════════════════════════════
CSS = """
:root{--bg:#110d1e;--card:#19142b;--ink:#eeeaf8;--muted:#a99fc8;--line:#30274f;
 --brand1:#9b7bff;--brand2:#b08cff;--ok:#4ade80;--okbg:#0f2e1d;--warn:#fbbf24;
 --warnbg:#33260a;--bad:#f87171;--badbg:#3a1216;--info:#c7b6ff;--infobg:#271a4f;
 --head:#1e0f40;--mono:'JetBrains Mono','Cascadia Code',Consolas,'DejaVu Sans Mono',monospace;
 color-scheme:dark}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);line-height:1.5;
 font-family:Inter,'Segoe UI',system-ui,-apple-system,Roboto,sans-serif;font-size:14px}
.top{background:linear-gradient(120deg,#2a1656 0%,#3d1f7a 60%,#6a3cc7 100%);color:#fff}
.top .in{max-width:1280px;margin:0 auto;padding:18px 20px;display:flex;align-items:center;gap:14px}
.top img{width:44px;height:44px;border-radius:11px}
.brand{font-weight:700;font-size:18px;letter-spacing:.2px}
.brand small{display:block;font-weight:500;font-size:12px;color:#cbbcf2;letter-spacing:.4px}
.top .sp{flex:1}
.top .mode{background:rgba(255,255,255,.1);border:1px solid rgba(255,255,255,.18);
 padding:6px 12px;border-radius:999px;font-size:12px}
.top button{background:rgba(255,255,255,.08);color:#fff;border:1px solid rgba(255,255,255,.2);
 border-radius:8px;padding:6px 10px;cursor:pointer;font:inherit;font-size:12px}
.wrap{max-width:1280px;margin:0 auto;padding:22px 20px 60px}
h1{font-size:26px;margin:4px 0 2px}
.sub{color:var(--muted);margin-bottom:18px}
.sub a{color:var(--brand1)}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin:14px 0 22px}
.kpi{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px 16px}
.kpi .k{font-size:11px;text-transform:uppercase;letter-spacing:.6px;color:var(--muted)}
.kpi .v{font-size:24px;font-weight:700;margin-top:2px}
.kpi .v.s{font-size:15px;word-break:break-all}
.kpi .d{font-size:12px;color:var(--muted)}
.kpi.accent{border-top:3px solid var(--brand1)}
h2{font-size:17px;margin:28px 0 12px;display:flex;align-items:center;gap:10px}
h2:before{content:"";width:4px;height:18px;border-radius:2px;
 background:linear-gradient(var(--brand1),var(--brand2))}
.card{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:18px 20px}
.lab{display:grid;grid-template-columns:1fr 1fr;gap:14px}
@media(max-width:860px){.lab{grid-template-columns:1fr}}
.primer{border:1px solid var(--line);border-radius:12px;padding:12px 14px}
.primer .t{font-size:11px;text-transform:uppercase;letter-spacing:.6px;color:var(--muted);
 display:flex;justify-content:space-between;align-items:center}
.primer .seq{font-family:var(--mono);font-size:17px;letter-spacing:1px;margin:6px 0 4px;
 word-break:break-all}
.primer .m{font-size:12px;color:var(--muted)}
.copy{border:1px solid var(--line);background:transparent;color:var(--ink);border-radius:6px;
 padding:2px 8px;font-size:11px;cursor:pointer}
dl.kv{display:grid;grid-template-columns:220px 1fr;gap:8px 16px;margin:16px 0 0;font-size:13px}
dl.kv dt{color:var(--muted)} dl.kv dd{margin:0}
ul.notes{margin:0;padding-left:18px;color:var(--bad)} ul.notes li{margin:2px 0}
ul.notes.warn{color:var(--warn)}
a.refl{color:var(--brand2);font-weight:600;text-decoration:none} a.refl:hover{text-decoration:underline}
ol.refs li{padding:3px 8px;border-radius:8px;display:grid;
 grid-template-columns:44px 1fr;column-gap:6px}
ol.refs li b{color:var(--brand2)}
ol.refs li.hl{background:#3d2378} ol.refs li.hl b{color:#fff}
.meltbox{position:relative;margin-top:8px;max-width:640px}
svg.melt{width:100%;height:auto;display:block;margin-top:6px;overflow:visible}
svg.melt .mline{fill:none;stroke:var(--brand2);stroke-width:2;stroke-linejoin:round}
svg.melt .mfill{fill:var(--brand2);opacity:.12;stroke:none}
svg.melt .mg{stroke:var(--line);stroke-width:1} svg.melt .ma{stroke:var(--muted);stroke-width:1}
svg.melt .mt{fill:var(--muted);font-size:11px} svg.melt .ml{fill:var(--ink);font-size:11.5px;font-weight:600}
svg.melt .mp{fill:var(--brand2);stroke:var(--card);stroke-width:2}
svg.melt .mx{stroke:var(--muted);stroke-width:1;stroke-dasharray:3 3}
.mtip{position:absolute;pointer-events:none;background:var(--card);border:1px solid var(--line);
 border-radius:8px;padding:4px 8px;font-size:12px;color:var(--ink);white-space:nowrap}
@media(max-width:700px){dl.kv{grid-template-columns:1fr}}
.chip{display:inline-block;padding:2px 9px;border-radius:999px;font-size:11.5px;font-weight:600;
 white-space:nowrap;margin:1px 2px 1px 0}
.chip.ok{background:var(--okbg);color:var(--ok)} .chip.warn{background:var(--warnbg);color:var(--warn)}
.chip.bad{background:var(--badbg);color:var(--bad)} .chip.info{background:var(--infobg);color:var(--info)}
.tbl{overflow-x:auto;border:1px solid var(--line);border-radius:14px;background:var(--card)}
table{width:100%;border-collapse:collapse;font-size:12.5px}
th{background:var(--head);color:#fff;text-align:left;padding:10px 10px;font-weight:600;
 white-space:nowrap;position:sticky;top:0}
td{padding:9px 10px;border-top:1px solid var(--line);vertical-align:top}
tr.s-ok td:first-child{box-shadow:inset 4px 0 0 var(--ok)}
tr.s-warn td:first-child{box-shadow:inset 4px 0 0 var(--warn)}
tr.s-bad td:first-child{box-shadow:inset 4px 0 0 var(--bad)}
td.seq,.mono{font-family:var(--mono);font-size:12px;word-break:break-all}
.muted{color:var(--muted)} .small{font-size:11.5px}
.note{border-radius:12px;padding:12px 14px;margin:14px 0;font-size:13px;border:1px solid var(--line);
 background:var(--card)}
.note.warn{border-left:4px solid var(--warn)} .note.bad{border-left:4px solid var(--bad)}
.note.info{border-left:4px solid var(--info)}
.jm{color:var(--brand1);font-weight:800}
details{margin-top:4px} summary{cursor:pointer;color:var(--muted);font-size:11.5px}
.legend{display:flex;gap:8px;flex-wrap:wrap;margin:8px 0 0}
.refs{font-size:12.5px;color:var(--muted);padding-left:18px}
.foot{margin-top:40px;text-align:center;color:var(--muted);font-size:12px}
.foot img{width:18px;height:18px;vertical-align:-4px;border-radius:4px;margin-right:4px}
a{color:var(--brand1)}
@media print{body{font-size:11px;-webkit-print-color-adjust:exact;print-color-adjust:exact}.top button,.copy{display:none}.tbl{overflow:visible}
 th{position:static}.card,.kpi,.tbl{break-inside:avoid}h2{break-after:avoid}}
"""

JS = """
document.addEventListener('mousemove',function(e){var s=e.target.closest&&e.target.closest('svg.melt');
 document.querySelectorAll('.mtip').forEach(function(t){if(!s||!t.parentNode.contains(s))t.hidden=true});
 document.querySelectorAll('svg.melt .mx').forEach(function(l){if(!s||!s.contains(l))l.setAttribute('visibility','hidden')});
 if(!s)return;var r=s.getBoundingClientRect(),vb=s.viewBox.baseVal,k=vb.width/r.width,
 x=(e.clientX-r.left)*k,x0=+s.dataset.x0,x1=+s.dataset.x1;if(x<x0||x>x1)return;
 var P=s.dataset.pts.split(';').map(function(q){return q.split(',').map(Number)});
 var a=P[0][0],b=P[P.length-1][0],t=a+(x-x0)/(x1-x0)*(b-a),best=P[0];
 P.forEach(function(q){if(Math.abs(q[0]-t)<Math.abs(best[0]-t))best=q});
 var ln=s.querySelector('.mx'),px=x0+(best[0]-a)/(b-a||1)*(x1-x0);ln.setAttribute('x1',px);
 ln.setAttribute('x2',px);ln.setAttribute('visibility','visible');
 var tip=s.parentNode.querySelector('.mtip');tip.hidden=false;
 tip.textContent=s.dataset.kind==='map'?('poz. '+best[0]+' · T50 '+best[1]+' °C'):(best[0].toFixed(1)+' °C · '+Math.round(best[1]*100)+' %');
 var br=s.parentNode.getBoundingClientRect();tip.style.left=(r.left-br.left+px/k+8)+'px';
 tip.style.top=(r.top-br.top+4)+'px'});
function rg(a,t){var c=a.closest('.view')||a.closest('section')||document;
 var e=c.querySelector('[data-ref="'+t+'"]'),s=a.closest('section.mode');
 if(!e&&s)e=s.querySelector('[data-ref="'+t+'"]');
 if(!e)e=document.querySelector('[data-ref="'+t+'"]');
 if(!e)return;document.querySelectorAll('ol.refs li.hl').forEach(function(x){x.classList.remove('hl')});
 if(!e.offsetParent){var v=e.closest('.view'),n=v&&document.querySelector('.nav[data-view="'+v.dataset.view+'"]');
  if(n)n.click()}
 setTimeout(function(){e.scrollIntoView({behavior:'auto',block:'center'});e.classList.add('hl')},0)}
document.addEventListener('click',function(ev){if(ev.target.closest&&ev.target.closest('button[data-view],[data-setmode]'))
 document.querySelectorAll('ol.refs li.hl').forEach(function(x){x.classList.remove('hl')})});
function cp(b,t){navigator.clipboard&&navigator.clipboard.writeText(t).then(function(){
 var o=b.textContent;b.textContent='%COPIED%';setTimeout(function(){b.textContent=o},1400)})}
"""


def _page(title, body, mode_label: str, generated: str) -> str:
    """The page of a single report (a gene, a summary) in both languages with a
    switch.

    `title` and `body` may be functions of no arguments — then we call them once
    per language; plain strings stay the same in both versions. What gets
    printed is the version on screen at that moment, and the PDF file name comes
    from the page title.
    """
    icon = _b64(asset("primer_design_icon_128.png"))
    mark = _b64(asset("primer_design_icon_32.png"))
    keep = i18n.LANG
    panes, tops, titles = [], [], {}
    try:
        for lang in ("pl", "en"):
            i18n.LANG = lang
            titles[lang] = title() if callable(title) else title
            sub_label = L("Raport", "Report")
            inner = body() if callable(body) else body
            cover = _cover_html(titles[lang].split(" — ")[0], icon,
                                [" · ".join(x for x in (sub_label, mode_label, generated) if x)])
            panes.append(
                f'<div class="pane{"" if lang == keep else " hide"}" data-lang="{lang}">'
                + cover
                + f'<div class="wrap">{inner}'
                f'<div class="foot"><img src="{mark}" alt="">{APP_NAME} {APP_VERSION} · '
                f'{L("wygenerowano", "generated")} {esc(generated)} · '
                f'{L("wyniki in silico wymagają walidacji laboratoryjnej (MIQE)", "in silico results require laboratory validation (MIQE)")}'
                f'<br>{L("Twórca programu nie ponosi odpowiedzialności za wyniki eksperymentów.", "The author of the program accepts no liability for experimental results.")}'
                "</div></div></div>")
            tops.append(f'<span class="tl{"" if lang == keep else " hide"}" data-lang="{lang}">'
                        f'{L("RT-qPCR · projektowanie starterów", "RT-qPCR · primer design")}'
                        "</span>")
    finally:
        i18n.LANG = keep
    btn_all = _bi("Drukuj / zapisz jako PDF", "Print / save as PDF", keep)
    sw = ('<div class="langsw">'
          + "".join(f'<button data-setlang="{x}"{" class=on" if x == keep else ""}>'
                    f"{x.upper()}</button>" for x in ("pl", "en"))
          + "</div>")
    return f"""<!DOCTYPE html>
<html lang="{keep}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(titles[keep])}</title><link rel="icon" href="{icon}">
<style>{CSS}{APP_CSS}{PRINT_CSS}</style>
<script>{JS.replace("%COPIED%", L("skopiowano ✓", "copied ✓"))}</script></head><body>
<div class="top"><div class="in"><img src="{icon}" alt="">
<div class="brand">{APP_NAME}<small>{"".join(tops)}</small></div>
<div class="sp"></div><span class="mode">{esc(mode_label)}</span>{sw}
<button data-print="all" data-t-pl="Drukuj / zapisz jako PDF"
 data-t-en="Print / save as PDF">{btn_all}</button></div></div>
{"".join(panes)}
<script>var RT={json.dumps(titles, ensure_ascii=False)};{APP_JS}</script></body></html>"""


def _lab_card_html(d: dict, p: dict) -> str:
    lab = d.get("lab") or {}
    pan = d.get("mode") == "pan"
    state = _state(p)
    badge = (_chip(L("REKOMENDOWANA", "RECOMMENDED"), "ok") if p.get("recommended") else
             _chip(L("niepełna weryfikacja — patrz statusy", "incomplete verification — see statuses"), "warn"))
    ta = min(p.get("left_tm_lab") or 0, p.get("right_tm_lab") or 0)
    ctx = p.get("junction_context")
    ctx_html = (f'<span class="mono">{esc(ctx[0])}<span class="jm">|</span>{esc(ctx[1])}</span>'
                if ctx else "—")
    fseq, rseq = p["left_seq"], p["right_seq"]
    at = assay_texts(p, lab)
    rows = []
    if p.get("user_pair"):
        notes = p.get("user_notes") or []
        rows.append((L("Uwagi do pary", "Issues with the pair"),
                     ("<ul class='notes'>" + "".join(f"<li>{esc(tr(x))}</li>" for x in notes)
                      + "</ul>") if notes else
                     _chip(L("brak — para spełnia kryteria profilu",
                             "none — the pair meets the profile criteria"), "ok")))
        if p.get("user_warnings"):
            rows.append((L("Ostrzeżenia (nie zdejmują rekomendacji)",
                           "Warnings (do not remove the recommendation)"),
                         "<ul class='notes warn'>" + "".join(
                             f"<li>{esc(tr(x))}</li>" for x in p["user_warnings"]) + "</ul>"))
        if p.get("user_info"):
            rows.append((L("Informacje", "Information"),
                         "<br>".join(esc(tr(x)) for x in p["user_info"])))
    rows += [
        (L("Amplikon", "Amplicon"),
         (f"{p['product_size']} bp {L('na', 'on')} {esc(p.get('template_acc') or d.get('main_accession'))} "
          f"({L('poz.', 'pos.')} {p['left_start'] + 1}–{p['right_start'] + 1}) · "
          f"{L('Tm amplikonu', 'amplicon Tm')} ≈ "
          f"{p.get('product_tm', '—')} °C ({L('orientacyjnie', 'approximate')})")
         if p.get("product_size") else L("brak produktu na wariantach genu",
                                         "no product on the gene's variants")),
        (L("Ochrona przed gDNA", "gDNA protection"), f"{_jk_chip(p)} {esc(p.get('gdna_text', ''))}"),
        (L("Kontekst złącza", "Junction context"), ctx_html),
        (L("Kryterium strategii", "Strategy criterion"), _chip(p.get("spec_text", ""), "ok" if p.get("spec_ok") else "bad")),
        ("Off-target (RNA) · gDNA", f"{_status_chip(p.get('offtarget_status', ''), 'offtarget')} "
                                    f"{_status_chip(p.get('gdna_status', ''), 'gDNA')}"),
        (L("Tm w warunkach reakcji", "Tm in reaction conditions"), f"F {p.get('left_tm_lab')} °C · R {p.get('right_tm_lab')} °C "
                                   f"<span class='muted'>(Mg²⁺ {lab.get('mg', '?')} mM, "
                                   f"{L('starter', 'primer')} {lab.get('primer_nm', '?')} nM, "
                                   f"dNTP {lab.get('dntp', '?')} mM)</span>"),
        (L("Temperatura przyłączania", "Annealing temperature"), L(f"gradient ok. {ta - 6:.0f}–{ta:.0f} °C; wybierz najwyższą "
                                       f"dającą niskie Cq i jeden pik topnienia",
                                       f"gradient approx. {ta - 6:.0f}–{ta:.0f} °C; choose the highest "
                                       f"giving a low Cq and a single melt peak")),
        (L("Struktury (w reakcji)", "Structures (in reaction)"),
         f"{L('spinka', 'hairpin')} {max(p['left_hairpin_tm'], p['right_hairpin_tm']):.0f} °C · dimer "
         f"{max(p['left_homodimer_tm'], p['right_homodimer_tm'], p['heterodimer_tm']):.0f} °C · "
         f"dimer 3′ {p['end_dimer_tm']:.0f} °C ({esc(p.get('end_dimer_detail', ''))}) · "
         f"{L('P(matryca)', 'P(template)')} F/R {_fmt_prob(p.get('site_pair_prob_f'))}/{_fmt_prob(p.get('site_pair_prob_r'))}"),
        ("SNP (dbSNP)", f"{_chip(at['snp'][0].split(' — ')[0], at['snp'][1])}"
                        + (f"<div class='muted small'>{esc('; '.join(p.get('snps') or []))}</div>"
                           if p.get('snps') else "")),
        (L("Struktura amplikonu", "Amplicon structure"),
         f"{esc(at['struct'][0])} {_chip(L('ok', 'ok') if at['struct'][1] == 'ok' else L('sprawdź', 'check'), at['struct'][1])}"),
        (L("Krzywa topnienia", "Melt curve"),
         f"{_chip(at['melt'][0], at['melt'][1]) if p.get('melt_tm') is not None else esc(at['melt'][0])}"
         f" · <a href='{UMELT_URL}' target='_blank'>uMELT</a>" + melt_svg(p)),
        *([(L("Sonda (TaqMan) 5′→3′", "Probe (TaqMan) 5′→3′"),
            f"<span class='mono'>{esc(at['probe'][0])}</span> "
            f"<button class='copy' onclick=\"cp(this,'{esc(p.get('probe_seq'))}')\">{L('kopiuj', 'copy')}</button>"
)]
          if 'probe' in at else []),
        (L("Sekwencja amplikonu", "Amplicon sequence"),
         (f"<span class='mono small' style='word-break:break-all'>{esc(p.get('amplicon_seq'))}</span> "
          f"<button class='copy' onclick=\"cp(this,'{esc(p.get('amplicon_seq'))}')\">{L('kopiuj', 'copy')}</button>")
         if p.get('amplicon_seq') else "—"),
        (L("Obowiązkowe kontrole", "Mandatory controls"), L(
            "NTC z krzywą topnienia (brak piku) · −RT · krzywa standardowa "
            "(wydajność, liniowość) · polimeraza hot-start · reakcje na lodzie",
            "NTC with a melt curve (no peak) · −RT · standard curve "
            "(efficiency, linearity) · hot-start polymerase · reactions on ice")),
    ]
    kv = "".join(f"<dt>{k}</dt><dd>{v}</dd>" for k, v in rows)
    copy = L("kopiuj", "copy")
    if p.get("user_pair"):
        badge = (_chip(L("TWOJA PARA — SPRAWDZENIE", "YOUR PAIR — CHECK"), "info") + " "
                 + (badge if p.get("recommended") else
                    _chip(L(f"uwagi: {len(p.get('user_notes') or [])}",
                            f"issues: {len(p.get('user_notes') or [])}"), "bad")
                    if p.get("user_notes") else badge)
                 + (" " + _chip(L(f"ostrzeżenia: {len(p['user_warnings'])}",
                                  f"warnings: {len(p['user_warnings'])}"), "warn")
                    if p.get("user_warnings") else ""))
    uname = f" · {esc(p.get('user_name'))}" if p.get("user_pair") else ""
    return f"""<h2>{L("Karta laboratoryjna — para", "Lab card — pair")} #{p['rank']}{uname} {badge}</h2>
<div class="card s-{state}"><div class="lab">
<div class="primer"><div class="t">Forward 5′→3′ <button class="copy" onclick="cp(this,'{fseq}')">{copy}</button></div>
<div class="seq">{esc(fseq)}</div><div class="m">{p['left_len']} nt · GC {p['left_gc']}% ·
Tm {p['left_tm']} °C · {esc(p.get('left_exons'))}</div></div>
<div class="primer"><div class="t">Reverse 5′→3′ <button class="copy" onclick="cp(this,'{rseq}')">{copy}</button></div>
<div class="seq">{esc(rseq)}</div><div class="m">{p['right_len']} nt · GC {p['right_gc']}% ·
Tm {p['right_tm']} °C · {esc(p.get('right_exons'))}</div></div></div>
<dl class="kv">{kv}</dl></div>""" + ("" if not pan else "")


def _pairs_table_html(d: dict) -> str:
    rows = []
    for p in d.get("pairs", []):
        st = _state(p)
        vp = p.get("variant_products") or {}
        det = "".join(f"<div>{esc(a)}: {esc(', '.join(v))}</div>" for a, v in vp.items())
        ots = "".join(f"<div>{esc(tr(x))}</div>" for x in (p.get("offtargets") or [])[:8])
        gds = "".join(f"<div>{esc(tr(x))}</div>" for x in (p.get("gdna_hits") or [])[:6])
        hst = p.get("host_status") or "not_run"
        hhs = "".join(f"<div>{esc(x)}</div>" for x in (p.get("host_hits") or [])[:6])
        rows.append(
            f'<tr class="s-{st} prow" data-rank="{p["rank"]}"><td><b>{p["rank"]}</b>'
            + ("<br>" + _chip(L("rekom.", "recom."), "ok") if p.get("recommended") else "")
            + (f'<div class="small">{esc(p.get("user_name"))}</div>'
               + (_chip(L(f"uwagi: {len(p.get('user_notes') or [])}",
                          f"issues: {len(p.get('user_notes') or [])}"), "bad")
                  if p.get("user_notes") else "")
               + (_chip(L(f"ostrz.: {len(p['user_warnings'])}",
                          f"warn.: {len(p['user_warnings'])}"), "warn")
                  if p.get("user_warnings") else "") if p.get("user_pair") else "") + "</td>"
            f'<td class="seq">{esc(p["left_seq"])}<div class="muted small">{esc(p.get("left_exons"))}</div>'
            + (f'<div class="muted small">{L("sonda", "probe")}: {esc(p.get("probe_seq"))}</div>'
               if p.get("probe_seq") else "") + '</td>'
            f'<td class="seq">{esc(p["right_seq"])}<div class="muted small">{esc(p.get("right_exons"))}</div></td>'
            f'<td>{p["product_size"]} bp<div class="muted small">{p["left_start"] + 1}–{p["right_start"] + 1}</div></td>'
            f'<td>{p["left_tm"]} / {p["right_tm"]}<div class="muted small">{L("reakcja", "reaction")}: '
            f'{p.get("left_tm_lab")} / {p.get("right_tm_lab")}</div></td>'
            f'<td>{_jk_chip(p)}<div class="muted small">{esc(p.get("gdna_text", ""))}</div></td>'
            f'<td>{_chip(p.get("spec_text", ""), "ok" if p.get("spec_ok") else "bad")}'
            + (f"<details><summary>{L('produkty na wariantach', 'products on variants')}</summary><div class='small muted'>{det}</div></details>" if det else "")
            + "</td>"
            f'<td>{_status_chip(p.get("offtarget_status", ""), "offtarget")}'
            + (f"<details><summary>{L('lista', 'list')}</summary><div class='small muted'>{ots}</div></details>" if ots else "")
            + f'</td><td>{_status_chip(p.get("gdna_status", ""), "gDNA")}'
            + (f"<details><summary>{L('lista', 'list')}</summary><div class='small muted'>{gds}</div></details>" if gds else "")
            + (f'<div style="margin-top:6px" class="muted small">{L("gospodarz", "host")}</div>'
               f'{_status_chip(hst, "host")}'
               + (f"<details><summary>{L('lista', 'list')}</summary><div class='small muted'>{hhs}</div></details>" if hhs else "")
               if not hst.startswith("not_run") else "")
            + f'</td><td>{_status_chip(p.get("snp_status") or "not_run", "snp3")}'
            + "</td>"
            f'<td class="small">{L("spinka", "hairpin")} {max(p["left_hairpin_tm"], p["right_hairpin_tm"]):.0f}°<br>'
            f'dimer {max(p["left_homodimer_tm"], p["right_homodimer_tm"], p["heterodimer_tm"]):.0f}°<br>'
            f'dimer 3′ {p["end_dimer_tm"]:.0f}°<br>'
            + (f'{L("sonda–starter", "probe–primer")} {p.get("probe_dimer_tm", 0):.0f}° / '
               f'3′→{L("sonda", "probe")} {p.get("probe_end_dimer_tm", 0):.0f}°<br>'
               if p.get("probe_seq") else "")
            + f'<span class="muted">3′ F/R/het '
            f'{p["homodimer3_left"]}/{p["homodimer3_right"]}/{p["heterodimer3"]}</span></td></tr>')
    th = "".join(f"<th>{h}</th>" for h in (
        "#", "Forward 5′→3′", "Reverse 5′→3′", L("Amplikon", "Amplicon"), "Tm F/R [°C]",
        L("Ochrona gDNA", "gDNA protection"), L("Kryterium strategii", "Strategy criterion"),
        "Off-target", "gDNA", "SNP", L("Struktury", "Structures")))
    return ('<div class="tbl"><table><thead><tr>' + th
            + '</tr></thead><tbody>' + "".join(rows) + "</tbody></table></div>"
            '<div class="legend">' + _chip(L("rekomendowana", "recommended"), "ok")
            + _chip(L("spełnia kryterium strategii, off-target/gDNA niesprawdzone lub wykryte",
                      "meets the strategy criterion, off-target/gDNA not checked or detected"), "warn")
            + _chip(L("nie spełnia kryterium strategii", "does not meet the strategy criterion"), "bad")
            + "</div>")


def _variants_html(d: dict) -> str:
    tx = d.get("transcripts") or []
    if not tx:
        return ""
    pan = d.get("mode") == "pan"
    rows = []
    for t in tx:
        flags = []
        if t.get("main"):
            flags.append(_chip(L("REFERENCJA", "REFERENCE") if pan else L("WARIANT GŁÓWNY", "MAIN VARIANT"), "info"))
        if pan and t.get("target"):
            flags.append(_chip(L("docelowy", "target"), "ok"))
        if t.get("mane"):
            flags.append(_chip("MANE Select", "ok"))
        elif t.get("refseq_select"):
            flags.append(_chip("RefSeq Select", "ok"))
        elif t.get("canonical"):
            flags.append(_chip("Ensembl canonical", "ok"))
        if t.get("predicted"):
            flags.append(_chip(L("przewidywany", "predicted"), "warn"))
        rows.append(f'<tr><td class="mono">{esc(t["accession"])}</td><td>{t["length"]} nt</td>'
                    f'<td>{t["exons"]}</td><td>{esc(t["type"])}</td><td>{"".join(flags)}</td>'
                    f'<td class="muted small">{esc(t.get("description", "")[:120])}</td></tr>')
    th = "".join(f"<th>{h}</th>" for h in (
        L("Akcesja", "Accession"), L("Długość", "Length"), L("Egzony", "Exons"), L("Typ", "Type"),
        "Status", L("Opis", "Description")))
    return (f'<h2>{L("Warianty transkrypcyjne", "Transcript variants")}</h2><div class="tbl">'
            f'<table><thead><tr>{th}</tr></thead><tbody>' + "".join(rows) + '</tbody></table></div>')


_REF_RX = re.compile(r"\[([0-9b,\s–\-]+)\]")


def _ref_links_html(text: str) -> str:
    """A text with the source numbers turned into links that scroll to the list of
    sources."""
    try:
        from gyracore_primer import methods
    except ImportError:
        return esc(text)
    out, pos = [], 0
    for mt in _REF_RX.finditer(text or ""):
        out.append(esc(text[pos:mt.start()]))
        tags = methods.ref_tags(mt.group(0))
        out.append(" ".join(f'<a href="#" class="refl" onclick="rg(this,\'{t}\');return false">'
                            f'{esc(t)}</a>' for t in tags) or esc(mt.group(0)))
        pos = mt.end()
    out.append(esc((text or "")[pos:]))
    return "".join(out)


def _refs_list_html(refs) -> str:
    return "".join(f'<li data-ref="{esc(t)}"><b>{esc(t)}</b><span>{esc(r)}</span></li>'
                   for t, r in refs)


def _hsize(n: int) -> str:
    return (f"{n / 1e9:.2f} GB" if n >= 1e9 else f"{n / 1e6:.1f} MB" if n >= 1e5
            else f"{n / 1e3:.0f} kB")


def _sources_html(recs: List[dict]) -> str:
    """\"Source data\": the data versions used in the project — a sentence for the
    methods section, the files with their SHA-256 sums, the tools."""
    if not recs:
        return ""
    from gyracore_primer.data import provenance
    en = i18n.LANG == "en"
    out = [f'<h2>{L("Dane źródłowe", "Source data")}</h2>']
    for r in recs:
        sent = provenance.method_sentence(r, en=en)
        js = sent.replace("\\", "\\\\").replace("'", "\\'").replace('"', "&quot;")
        rows = []
        for f in r.get("files") or []:
            sz = f.get("size") or 0
            name = esc(f.get("name", ""))
            if f.get("url"):
                name = f'<a href="{esc(f["url"])}">{name}</a>'
            extra = []
            if f.get("copy_in_program"):
                extra.append(L("kopia w folderze programu", "copy in the program folder"))
            if f.get("missing"):
                extra.append(L("pliku już nie ma", "file no longer present"))
            rows.append(f'<tr><td>{esc(tr(f.get("role", "")))}</td><td>{name}'
                        + (f'<div class="muted small">{esc("; ".join(extra))}</div>' if extra else "")
                        + f'</td><td>{_hsize(sz)}</td><td>{esc(f.get("modified", ""))}</td>'
                        f'<td class="mono small" style="word-break:break-all">{esc(f.get("sha256", "—"))}</td></tr>')
        tools = " · ".join(x for x in (
            f'GyraCore {r.get("gyracore")}' if r.get("gyracore") else "",
            f'BLAST+ {r.get("blast_plus")}' if r.get("blast_plus") else "",
            (L("indeks zbudowano ", "index built ") + r["index_built"]) if r.get("index_built") else "",
            (f'{r["transcripts"]:,} ' + L("transkryptów", "transcripts")).replace(",", " ")
            if r.get("transcripts") else "") if x)
        warn = ""
        if not r.get("release_known") and r.get("source") == "NCBI RefSeq":
            warn = (f'<p class="muted small">{L("Wydanie adnotacji nie jest znane (dane pobrane przed wersją 1.26.0) — podaj datę pobrania i sumę SHA-256; dokładne wydanie można pobrać w oknie „Moje organizmy”.", "The annotation release is not known (data downloaded before version 1.26.0) — give the download date and the SHA-256 checksum; an exact release can be downloaded in the “My organisms” window.")}</p>')
        out.append(
            f'<div class="card"><b>{esc(tr(r.get("data_version", "")))}</b>'
            + (f' <span class="muted small">· {L("strategie", "strategies")}: {esc(", ".join(strategy_label(x, x) for x in r.get("modes") or []))}</span>'
               if r.get("modes") else "")
            + f'<div style="margin:10px 0 6px" class="muted small">{L("Do metod publikacji", "For the methods section")}'
              f' <button class="copy" onclick="cp(this,\'{js}\')">{L("kopiuj", "copy")}</button></div>'
            f'<div style="padding:10px 12px;border-left:3px solid #7C5CFF;background:rgba(124,92,255,.08);'
            f'border-radius:8px">{esc(sent)}</div>'
            + (f'<div class="tbl" style="margin-top:12px"><table><thead><tr><th>{L("Rola", "Role")}</th>'
               f'<th>{L("Plik", "File")}</th><th>{L("Rozmiar", "Size")}</th>'
               f'<th>{L("Data pliku", "File date")}</th><th>SHA-256</th></tr></thead><tbody>'
               + "".join(rows) + "</tbody></table></div>" if rows else "")
            + (f'<p class="muted small" style="margin-top:8px">{esc(tools)}</p>' if tools else "")
            + warn + "</div>")
    return "".join(out)


def _methods_html(d: dict) -> str:
    m = d.get("methods") or []
    refs = d.get("references") or []
    if not m:
        return ""
    kv = "".join(f"<dt>{_ref_links_html(k)}</dt><dd>{_ref_links_html(v)}</dd>" for k, v in m)
    try:                       # sources added in newer versions (shared numbering)
        from gyracore_primer import methods
        have = {t for t, _r in refs}
        refs = list(refs) + [(t, r) for t, r in methods.REFERENCES if t not in have]
        refs.sort(key=lambda r: (int("".join(c for c in r[0] if c.isdigit()) or 0), r[0]))
    except ImportError:
        pass
    rf = _refs_list_html(refs)
    return (f'<h2>{L("Metodyka", "Methods")}</h2><div class="card"><dl class="kv" style="margin:0">{kv}</dl></div>'
            f'<h2>{L("Źródła", "References")}</h2><ol class="refs" style="list-style:none;padding-left:0">{rf}</ol>')


def gene_html(d: dict, link_index: bool = True) -> str:
    d = _loc(d)
    return _page(lambda: f"{d.get('symbol')} — {L('raport genu', 'gene report')} — {APP_NAME}",
                 lambda: gene_body(d, link_index),
                 d.get("mode_label", ""), d.get("generated", ""))


def gene_body(d: dict, link_index: bool = True, anchor_back: Optional[str] = None,
              methods: bool = True) -> str:
    d = _loc(d)
    pan = d.get("mode") == "pan"
    kp = [(L("Gen", "Gene"), d.get("symbol"), f"Gene ID {d.get('gene_id')}", "s"),
          (L("Referencja", "Reference") if pan else L("Wariant główny", "Main variant"), d.get("main_accession") or "—",
           f"{d.get('main_label', '')} · {d.get('main_length', 0)} nt", "s"),
          (L("Warianty genu", "Gene variants"), d.get("n_transcripts", 0), "", ""),
          ]
    if pan:
        kp += [(L("Warianty docelowe", "Target variants"), d.get("n_targets", 0), "", ""),
               (L("Złącza wspólne", "Shared junctions"), f"{d.get('n_common_junctions', 0)}/{d.get('n_junctions', 0)}",
                L("regiony wspólne", "shared regions") + f" {d.get('common_nt', 0)} nt", ""),
               (L("Pary pan-izoformowe", "Pan-isoform pairs"), d.get("n_specific", 0), L("z", "of") + f" {len(d.get('pairs', []))}", "")]
    else:
        kp += [(L("Złącza unikalne", "Unique junctions"), f"{d.get('n_unique_junctions', 0)}/{d.get('n_junctions', 0)}", "", ""),
               (L("Tylko wariant główny", "Main variant only"), d.get("n_specific", 0), L("z", "of") + f" {len(d.get('pairs', []))} " + L("par", "pairs"), "")]
    kp.append((L("Rekomendowane", "Recommended"), d.get("n_recommended", 0), "", ""))
    kpis = "".join(f'<div class="kpi{" accent" if i == len(kp) - 1 else ""}"><div class="k">{esc(k)}'
                   f'</div><div class="v {s}">{esc(v)}</div><div class="d">{esc(dd)}</div></div>'
                   for i, (k, v, dd, s) in enumerate(kp))
    body = [f'<h1>{esc(d.get("symbol"))}</h1><div class="sub">{esc(d.get("mode_label"))} · '
            f'{L("źródło", "source")}: {esc(d.get("source", "—"))} · {L("organizm", "organism")}: '
            f'{esc(d.get("organism", "—"))} · {L("profil", "profile")}: {esc(d.get("profile", "—"))}'
            + (f' · <a href="../index.html">{L("← wszystkie geny", "← all genes")}</a>'
               if link_index else "")
            + (f' · <a href="{anchor_back}">{L("↑ podsumowanie", "↑ summary")}</a>'
               if anchor_back else "")
            + f'</div><div class="kpis">{kpis}</div>']
    if d.get("status") != "ok":
        body.append(f'<div class="note bad"><b>Status: {esc(d.get("status"))}.</b> '
                    f'{esc(d.get("note"))}</div>')
    elif d.get("note"):
        body.append(f'<div class="note warn">{esc(d.get("note"))}</div>')
    if not d.get("checked"):
        body.append(_db_links_html(d))
    if d.get("pairs"):
        body.append(_lab_card_html(d, d["pairs"][0]))
        body.append(f"<h2>{L('Wszystkie pary starterów', 'All primer pairs')}</h2>"
                    + _pairs_table_html(d))
        body.append('<div class="note info">' + L(
            'Pozycje i złącza są liczone od 1 na sekwencji '
            + ("referencji" if pan else "wariantu głównego")
            + ' („X|X+1” = między ostatnią bazą egzonu a pierwszą bazą następnego). '
            'Złącze ekson–ekson ogranicza, ale nie wyklucza amplifikacji gDNA — '
            'kontrole −RT i NTC są obowiązkowe.',
            'Positions and junctions are counted from 1 on the '
            + ("reference" if pan else "main variant")
            + ' sequence (“X|X+1” = between the last base of an exon and the first base of the '
            'next one). An exon–exon junction limits, but does not exclude, gDNA amplification — '
            '−RT and NTC controls are mandatory.') + '</div>')
    body.append(_variants_html(d))
    if methods:
        body.append(_methods_html(d))
    return "\n".join(body)


def index_html(items: List[dict], run: dict, combined: bool = False) -> str:
    """The summary as a page of its own. We build the content once per language —
    otherwise the PL/EN switch would show the same thing twice."""
    return _page(lambda: f"{L('Podsumowanie', 'Summary')} — {APP_NAME}",
                 lambda: _index_body(items, run, combined),
                 _loc(run).get("mode_label", ""),
                 datetime.datetime.now().strftime("%Y-%m-%d %H:%M"))


def _index_body(items: List[dict], run: dict, combined: bool = False) -> str:
    items = [_loc(d) for d in items]
    run = _loc(run)
    ok = [d for d in items if d.get("status") == "ok"]
    pan = run.get("mode") == "pan"
    kp = [(L("Geny", "Genes"), len(items)), (L("Z parami", "With pairs"), len(ok)),
          ((L("Z parą pan-izoformową", "With pan-isoform pair") if pan else L("Z parą specyficzną", "With specific pair")),
           sum(1 for d in ok if d.get("n_specific"))),
          (L("Z parą rekomendowaną", "With recommended pair"), sum(1 for d in ok if d.get("n_recommended")))]
    kpis = "".join(f'<div class="kpi{" accent" if i == 3 else ""}"><div class="k">{k}</div>'
                   f'<div class="v">{v}</div></div>' for i, (k, v) in enumerate(kp))
    rows = []
    for d in items:
        p = (d.get("pairs") or [None])[0]
        if combined:
            link = f'<a href="#g-{esc(d.get("symbol"))}">{L("szczegóły ↓", "details ↓")}</a>'
            pdf = ""
        else:
            link = f'<a href="{esc(d.get("symbol"))}/report.html">{L("raport →", "report →")}</a>'
            pdf = f'<a href="{esc(d.get("symbol"))}/report.pdf">PDF</a>'
        st = _chip("OK", "ok") if d.get("status") == "ok" else _chip(
            d.get("status", "?").replace("_", " "), "bad")
        if p:
            rows.append(
                f'<tr class="s-{_state(p)}"><td><b>{esc(d.get("symbol"))}</b><div class="muted small">'
                f'{esc(d.get("gene_id"))}</div></td><td class="mono">{esc(d.get("main_accession"))}</td>'
                f'<td class="seq">{esc(p["left_seq"])}</td><td class="seq">{esc(p["right_seq"])}</td>'
                f'<td>{p["product_size"]} bp</td><td>{_jk_chip(p)}</td>'
                f'<td>{_chip(p.get("spec_text", ""), "ok" if p.get("spec_ok") else "bad")}</td>'
                f'<td>{_status_chip(p.get("offtarget_status", ""), "offtarget")}</td>'
                f'<td>{_status_chip(p.get("gdna_status", ""), "gDNA")}</td><td>{st}</td>'
                f'<td>{link}<br>{pdf}</td></tr>')
        else:
            rows.append(f'<tr class="s-bad"><td><b>{esc(d.get("symbol"))}</b></td>'
                        f'<td class="mono">{esc(d.get("main_accession"))}</td>'
                        f'<td colspan="7" class="muted small">{esc(d.get("note"))}</td>'
                        f'<td>{st}</td><td>{link if d.get("main_accession") else ""}</td></tr>')
    meth = "" if combined else (_methods_html(items[0]) if items else "")
    th = "".join(f"<th>{h}</th>" for h in (
        L("Gen", "Gene"), L("Wariant / ref.", "Variant / ref."), "Forward 5′→3′", "Reverse 5′→3′",
        L("Amplikon", "Amplicon"), L("Ochrona gDNA", "gDNA protection"),
        L("Kryterium", "Criterion"), "Off-target", "gDNA", "Status", L("Raport", "Report")))
    body = (f'<h1 id="top">{L("Podsumowanie projektu", "Project summary")}</h1><div class="sub">'
            f'{esc(run.get("mode_label"))} · {L("organizm", "organism")}: '
            f'{esc(run.get("organism", "—"))} · {L("profil", "profile")}: {esc(run.get("profile", "—"))}'
            + ("" if combined else f' · <a href="summary_report.pdf">'
               f'{L("raport zbiorczy PDF", "summary report PDF")}</a>')
            + '</div>'
            f'<div class="kpis">{kpis}</div><h2>{L("Geny — najlepsza para", "Genes — best pair")}</h2>'
            f'<div class="tbl"><table><thead><tr>{th}'
            '</tr></thead><tbody>' + "".join(rows) + "</tbody></table></div>"
            + _miqe_html(items, links=not combined) + meth)
    if combined:
        for d in items:
            body += (f'<hr style="border:0;border-top:1px solid var(--line);margin:40px 0 10px">'
                     f'<section id="g-{esc(d.get("symbol"))}">'
                     + gene_body(d, link_index=False, anchor_back="#top", methods=False)
                     + "</section>")
        if items:
            body += _methods_html(items[0])
    return body


# ══════════════════════════════════════════════════════════════════════════════
#  THE INTERACTIVE REPORT (one file): the summary, the gene list, the strategy switch
# ══════════════════════════════════════════════════════════════════════════════
APP_CSS = """
.app{display:grid;grid-template-columns:270px 1fr;min-height:calc(100vh - 80px)}
.side{border-right:1px solid var(--line);background:#150f27;padding:16px 12px;position:sticky;
 top:0;align-self:start;height:calc(100vh - 80px);overflow:auto}
.side .grp{font-size:11px;text-transform:uppercase;letter-spacing:.7px;color:var(--muted);
 margin:16px 8px 6px}
.nav{display:flex;align-items:center;gap:10px;width:100%;text-align:left;background:none;border:0;
 color:var(--ink);padding:9px 10px;border-radius:10px;cursor:pointer;font:inherit;font-size:13.5px}
.nav:hover{background:#221a3c}
.nav.on{background:var(--brand1);color:#fff}
.nav .dot{width:9px;height:9px;border-radius:50%;flex:none}
.nav .gm{margin-left:auto;font-size:11px;color:var(--muted)} .nav.on .gm{color:#efe8ff}
.dot.ok{background:var(--ok)} .dot.warn{background:var(--warn)} .dot.bad{background:var(--bad)}
.search{width:100%;background:#0f0b1c;border:1px solid var(--line);color:var(--ink);
 border-radius:10px;padding:8px 10px;font:inherit;font-size:13px;margin:4px 0 6px}
.mainv{padding:24px 28px 60px;min-width:0}
.seg{display:inline-flex;background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.18);
 border-radius:999px;padding:3px}
.seg button{border:0;background:none;color:#e9e1ff;padding:6px 14px;border-radius:999px;
 cursor:pointer;font:inherit;font-size:12.5px}
.seg button.on{background:#fff;color:#3d1f7a;font-weight:700}
.seglbl{font-size:12px;color:#cbbcf2;margin-right:8px}
.tabs{display:flex;gap:6px;border-bottom:1px solid var(--line);margin:22px 0 16px}
.tabs button{background:none;border:0;color:var(--muted);padding:10px 14px;cursor:pointer;
 font:inherit;font-size:13.5px;border-bottom:2px solid transparent}
.tabs button.on{color:var(--ink);border-bottom-color:var(--brand1);font-weight:600}
.hide{display:none!important}
tr.go,tr.prow{cursor:pointer} tr.go:hover td,tr.prow:hover td{background:#1f1836}
tr.prow.on td{background:#241b42}
.lead{color:var(--muted);max-width:900px;margin:-6px 0 18px}
.pill{display:inline-block;padding:3px 10px;border-radius:999px;background:var(--infobg);
 color:var(--info);font-size:12px;font-weight:600}
.mainv td.seq,.mainv td.mono{white-space:nowrap;word-break:normal}
.ck{display:inline-flex;align-items:center;gap:4px;margin-right:10px;white-space:nowrap;
 font-size:12px}
.ck b{display:inline-grid;place-items:center;width:18px;height:18px;border-radius:50%;
 font-size:11px}
.ck.ok b{background:var(--okbg);color:var(--ok)} .ck.warn b{background:var(--warnbg);color:var(--warn)}
.ck.bad b{background:var(--badbg);color:var(--bad)}
.mainv td{min-width:70px}
.mainv .tbl{overflow-x:auto}
@media(max-width:900px){.app{grid-template-columns:1fr}.side{position:static;height:auto}}
/* ── the project tree in the side panel ───────────────────────────────────── */
.tree details{margin:0 0 2px}
.tree summary{list-style:none;cursor:pointer;display:flex;align-items:center;gap:8px;
 padding:9px 10px;border-radius:10px;font-size:13.5px;color:var(--ink)}
.tree summary::-webkit-details-marker{display:none}
.tree summary:before{content:"▸";color:var(--muted);font-size:11px;transition:transform .12s}
.tree details[open]>summary:before{transform:rotate(90deg)}
.tree summary:hover{background:#221a3c}
.tree .top1>details>summary,.tree>details.top1>summary{font-weight:700;letter-spacing:.2px}
.tree .n{margin-left:auto;font-size:11px;color:var(--muted);background:#221a3c;
 border-radius:999px;padding:1px 8px}
.tree .leaves{padding-left:12px;border-left:1px solid var(--line);margin-left:14px}
.tree .top1{margin-bottom:6px}
/* ── the language switch ──────────────────────────────────────────────────── */
.langsw{display:inline-flex;background:rgba(255,255,255,.08);
 border:1px solid rgba(255,255,255,.2);border-radius:999px;padding:3px;margin-right:10px}
.langsw button{border:0;background:none;color:#e9e1ff;padding:5px 12px;border-radius:999px;
 cursor:pointer;font:inherit;font-size:12px;font-weight:600}
.langsw button.on{background:#fff;color:#3d1f7a}
/* ── the analyses of the extra tools ──────────────────────────────────────── */
.mainv .sub{border-left:2px solid var(--line);padding-left:14px;margin:10px 0}
.mainv .subh{font-size:11px;text-transform:uppercase;letter-spacing:.6px;color:var(--muted);
 margin-bottom:4px}
pre.struct{font-family:var(--mono);font-size:12px;background:var(--card);
 border:1px solid var(--line);border-radius:10px;padding:10px 12px;overflow-x:auto;margin:6px 0}
h3,h4,h5{font-size:14px;margin:18px 0 6px;color:var(--ink)}
h4,h5{font-size:13px;color:var(--muted);text-transform:uppercase;letter-spacing:.5px}
/* ── the reviewer pack: the code and the method description ───────────────── */
pre.code{font-family:var(--mono);font-size:11.5px;line-height:1.5;background:#120e22;
 font-variant-ligatures:none;
 border:1px solid var(--line);border-radius:10px;padding:12px 14px;overflow-x:auto;
 margin:4px 0 10px;white-space:pre;tab-size:4}
pre.code.doc{color:var(--muted);white-space:pre-wrap}
.srcf{font-family:var(--mono);font-size:11px;color:var(--muted);margin:14px 0 2px}
.srcf b{color:var(--brand1);font-weight:600}
td.mono{font-family:var(--mono);font-size:12px}
/* ── the title page: in print only ────────────────────────────────────────── */
.cover{display:none}
"""

PRINT_CSS = """
/* Print (and the browser's PDF): a white page, not a copy of the dark one.
   The whole report is printed in the language shown at that moment. */
@media print{
 :root{--bg:#fff;--card:#fff;--ink:#111318;--muted:#55596b;--line:#c7c9d6;--head:#ece9f6;
  --brand1:#4a2d8f;--brand2:#4a2d8f;--ok:#166534;--okbg:#eaf6ee;--warn:#8a5a06;
  --warnbg:#fdf3e2;--bad:#a81f31;--badbg:#fdeaec;--info:#3a2b7a;--infobg:#eeeaf8;
  color-scheme:light}
 @page{margin:18mm 15mm 16mm}
 body{background:#fff;color:#111318;font-size:10.5pt;line-height:1.45}
 .top,.side,.langsw,.top button,.copy,.search,.tabs,.mtip{display:none!important}
 .app{display:block}.mainv{padding:0}
 .pane.hide{display:none!important}
 .view.hide,.tab.hide,.pcard.hide{display:block!important}
 body.printone .view.hide{display:none!important}
 body.printone .cover{display:none!important}
 body.printone .view{break-before:auto}
 .screen{display:none!important}
 .tbl{overflow:visible}
 table{width:100%}
 th{white-space:normal}
 .mainv td.seq,.mainv td.mono,td.seq,.mono,.primer .seq{white-space:normal!important;
  word-break:break-all}
 .mainv td{min-width:0}
 .view{break-before:page}
 .cover{display:block!important;text-align:center;padding:38mm 0 0;break-after:page}
 .cover img{width:74px;height:74px;border-radius:16px}
 .cover h1{font-size:28px;margin:14px 0 6px}
 .cover .ct{font-size:12px;letter-spacing:1px;text-transform:uppercase;color:var(--muted);
  margin-top:12px}
 .cover .cs{color:var(--muted);font-size:12px}
 .cover .note{max-width:150mm;margin:26mm auto 0;text-align:left}
 .card,.kpi,.tbl,.primer,.note,pre.struct{break-inside:avoid;
  background:#fff;border:1px solid var(--line)}
 /* the code in the reviewer pack: a long function may run onto the next page,
    but the header with the file and the line numbers has to stay with it */
 pre.code{background:#f7f6fb;border:1px solid var(--line);font-size:8.2pt;line-height:1.35;
  white-space:pre-wrap;word-break:break-word;break-inside:auto;padding:8px 10px}
 .srcf{break-after:avoid;color:#55596b}
 .srcf b{color:#4a2d8f}
 .kpis{grid-template-columns:repeat(4,1fr)}
 h1{font-size:19pt;margin:0 0 2px}h2{font-size:13pt;break-after:avoid;margin:16px 0 8px}
 h3{font-size:11.5pt;break-after:avoid}h4,h5{font-size:10pt;break-after:avoid}
 th{background:var(--head);color:#111318;position:static;border-bottom:1px solid var(--line)}
 table{font-size:9pt}td{padding:5px 7px}
 a{color:#111318;text-decoration:none}
 a.refl{color:var(--brand1);font-weight:600}
 .chip{border:1px solid var(--line)}
 svg.melt .mp{stroke:#fff}
 .foot{border-top:1px solid var(--line);padding-top:8px;margin-top:18px;break-before:avoid}
}
"""

APP_JS = r"""
(function(){
 var S={lang:(document.documentElement.lang||'pl'),view:''};
 function q(s,r){return (r||document).querySelectorAll(s)}
 function cssq(v){return String(v).replace(/(["\\])/g,'\\$1')}
 function has(v){return !!v&&!!document.querySelector('.view[data-view="'+cssq(v)+'"]')}
 function first(){var e=document.querySelector('.pane .view');return e?e.dataset.view:''}
 function apply(push){
  if(!has(S.view)) S.view=first();
  q('.pane').forEach(function(p){p.classList.toggle('hide',p.dataset.lang!==S.lang)});
  q('.tl').forEach(function(p){p.classList.toggle('hide',p.dataset.lang!==S.lang)});
  q('.langsw button').forEach(function(b){b.classList.toggle('on',b.dataset.setlang===S.lang)});
  document.documentElement.lang=S.lang;
  if(window.RT&&RT[S.lang]) document.title=RT[S.lang];
  q('[data-print]').forEach(function(b){            // dataset gubi myślnik w nazwie
   var t=b.getAttribute('data-t-'+S.lang); if(t) b.title=t});
  q('.view').forEach(function(e){e.classList.toggle('hide',e.dataset.view!==S.view)});
  q('.nav[data-view]').forEach(function(e){
   var on=e.dataset.view===S.view; e.classList.toggle('on',on);
   if(on){var d=e.parentNode; while(d&&d!==document.body){
    if(d.tagName==='DETAILS') d.open=true; d=d.parentNode}}});
  if(push!==false){var h='#'+S.lang+'/'+S.view;
   if(location.hash!==h){try{history.pushState(null,'',h)}catch(e){location.hash=h}}}
  window.scrollTo(0,0);
 }
 function fromHash(){
  var h=decodeURIComponent(location.hash.slice(1)); if(!h) return;
  var i=h.indexOf('/'), l=i<0?'':h.slice(0,i);
  if(l==='pl'||l==='en'){S.lang=l;S.view=h.slice(i+1)} else {S.view=h}
 }
 document.addEventListener('click',function(ev){
  var t=ev.target.closest('[data-setlang],[data-view],[data-go],[data-tab],tr.prow');
  if(!t) return;
  if(t.dataset.setlang){S.lang=t.dataset.setlang;apply();return}
  if(t.dataset.go){S.view=S.view.replace(/\/g\/[^/]*$/,'')+'/g/'+t.dataset.go;
   if(!has(S.view)){var p=document.querySelector('.pane .view[data-view$="/g/'+
    cssq(t.dataset.go)+'"]'); if(p) S.view=p.dataset.view}
   apply();return}
  if(t.classList.contains('nav')&&t.dataset.view){S.view=t.dataset.view;apply();return}
  var g=t.closest('.view');
  if(t.dataset.tab&&g){q('.tabs button',g).forEach(function(b){b.classList.toggle('on',b===t)});
   q('.tab',g).forEach(function(p){p.classList.toggle('hide',p.dataset.tab!==t.dataset.tab)});return}
  if(t.classList.contains('prow')&&g){var r=t.dataset.rank;
   q('.pcard',g).forEach(function(c){c.classList.toggle('hide',c.dataset.rank!==r)});
   q('tr.prow',g).forEach(function(x){x.classList.toggle('on',x.dataset.rank===r)});
   var b=g.querySelector('.tabs button[data-tab="card"]'); if(b) b.click();}
 });
 q('.search').forEach(function(sb){sb.addEventListener('input',function(){
  var v=sb.value.toLowerCase(), box=sb.parentNode;
  q('.nav.gene',box).forEach(function(e){
   e.classList.toggle('hide',!!v&&e.dataset.name.indexOf(v)<0)})})});
 function heading(){var v=document.querySelector('.pane:not(.hide) .view:not(.hide)');
  var h=v&&v.querySelector('h1,h2'); return h?h.textContent.trim():''}
 function printNow(one){
  var t=document.title;
  if(one){document.body.classList.add('printone');
   var h=heading(); if(h) document.title=h+' — '+t}
  window.print();
  document.body.classList.remove('printone'); document.title=t;
 }
 window.addEventListener('afterprint',function(){
  document.body.classList.remove('printone')});
 q('[data-print]').forEach(function(b){b.addEventListener('click',function(){
  printNow(b.dataset.print==='one')})});
 window.addEventListener('popstate',function(){fromHash();apply(false)});
 fromHash(); apply(false);
})();
"""


def _gene_kpis(d: dict) -> str:
    pan = d.get("mode") == "pan"
    kp = [(L("Referencja", "Reference") if pan else L("Wariant główny", "Main variant"),
           d.get("main_accession") or "—", f"{d.get('main_label', '')} · {d.get('main_length', 0)} nt", "s"),
          (L("Warianty genu", "Gene variants"), d.get("n_transcripts", 0), "", "")]
    if pan:
        kp += [(L("Warianty docelowe", "Target variants"), d.get("n_targets", 0), "", ""),
               (L("Złącza wspólne", "Shared junctions"),
                f"{d.get('n_common_junctions', 0)}/{d.get('n_junctions', 0)}",
                L("regiony wspólne", "shared regions") + f" {d.get('common_nt', 0)} nt", ""),
               (L("Pary pan-izoformowe", "Pan-isoform pairs"), d.get("n_specific", 0),
                L("z", "of") + f" {len(d.get('pairs', []))}", "")]
    else:
        kp += [(L("Złącza unikalne", "Unique junctions"),
                f"{d.get('n_unique_junctions', 0)}/{d.get('n_junctions', 0)}", "", ""),
               (L("Tylko wariant główny", "Main variant only"), d.get("n_specific", 0),
                L("z", "of") + f" {len(d.get('pairs', []))} " + L("par", "pairs"), "")]
    kp.append((L("Rekomendowane", "Recommended"), d.get("n_recommended", 0), "", ""))
    return '<div class="kpis">' + "".join(
        f'<div class="kpi{" accent" if i == len(kp) - 1 else ""}"><div class="k">{esc(k)}</div>'
        f'<div class="v {sz}">{esc(v)}</div><div class="d">{esc(dd)}</div></div>'
        for i, (k, v, dd, sz) in enumerate(kp)) + "</div>"


PRIMERBANK_URL = "https://pga.mgh.harvard.edu/primerbank/"
QPRIMERDB_URL = "https://qprimerdb.biodb.org/"


def db_links(d: dict) -> List[tuple]:
    """The databases of validated / ready pairs for a gene: [(name, address,
    description)]. PrimerBank — human and mouse only [28]; qPrimerDB 2.0 — 1172
    organisms [29]."""
    if d.get("target_kind") == "dna":
        return []                      # the pair databases are about transcripts, not DNA regions
    org = (d.get("organism") or "Homo sapiens").lower()
    out = []
    if org.startswith(("homo sapiens", "mus musculus")):
        out.append(("PrimerBank", PRIMERBANK_URL,
                    L("człowiek i mysz, część par sprawdzona doświadczalnie",
                      "human and mouse, some pairs validated experimentally")))
    out.append(("qPrimerDB", QPRIMERDB_URL,
                L("1172 organizmy, pary specyficzne dla genu (obliczeniowo)",
                  "1172 organisms, gene-specific pairs (computed)")))
    return out


def _db_links_html(d: dict) -> str:
    if not db_links(d):
        return ""
    sym = esc(d.get("symbol") or d.get("query") or "")
    links = " · ".join(f'<a href="{u}" target="_blank">{esc(n)}</a> '
                       f'<span class="muted small">({esc(t)})</span>' for n, u, t in db_links(d))
    return ('<div class="note info">' + L("Gotowe pary w bazach", "Ready-made pairs in databases")
            + f": {links}. " + L(f"Wyszukaj tam gen <b>{sym}</b>, a znalezioną parę wpisz w polu „Geny” "
                                 f"jako „{sym} FORWARD REVERSE” — program sprawdzi ją tak jak swoje "
                                 "pary [28, 29].",
                                 f"Search there for the gene <b>{sym}</b> and enter a pair you find in the "
                                 f"“Genes” field as “{sym} FORWARD REVERSE” — the program will check it "
                                 "like its own pairs [28, 29].") + "</div>")


def _gene_view(d: dict) -> str:
    d = _loc(d)
    pairs = d.get("pairs") or []
    tx = d.get("transcripts") or []
    out = [f'<h1>{esc(d.get("symbol"))}</h1><div class="sub">Gene ID {esc(d.get("gene_id"))} · '
           f'{esc(d.get("mode_label"))} · {L("źródło", "source")}: {esc(d.get("source", "—"))}</div>',
           _gene_kpis(d)]
    if d.get("status") != "ok":
        out.append(f'<div class="note bad"><b>Status: {esc(d.get("status"))}.</b> '
                   f'{esc(d.get("note"))}</div>')
    elif d.get("note"):
        out.append(f'<div class="note warn">{esc(d.get("note"))}</div>')
    if not d.get("checked"):
        out.append(_db_links_html(d))
    if not pairs:
        return "".join(out)
    tabs = [("card", L("Karta laboratoryjna", "Lab card")),
            ("pairs", L("Wszystkie pary", "All pairs") + f" ({len(pairs)})")]
    if tx:
        tabs.append(("vars", L("Warianty transkrypcyjne", "Transcript variants") + f" ({len(tx)})"))
    out.append('<div class="tabs">' + "".join(
        f'<button data-tab="{k}" class="{"on" if i == 0 else ""}">{esc(t)}</button>'
        for i, (k, t) in enumerate(tabs)) + "</div>")
    cards = "".join(f'<div class="pcard{"" if i == 0 else " hide"}" data-rank="{p["rank"]}">'
                    f'{_lab_card_html(d, p)}</div>' for i, p in enumerate(pairs))
    out.append(f'<div class="tab" data-tab="card">{cards}</div>')
    out.append('<div class="tab hide" data-tab="pairs"><p class="lead screen">'
               + L("Kliknij parę, aby zobaczyć jej kartę laboratoryjną.",
                   "Click a pair to see its lab card.")
               + "</p>" + _pairs_table_html(d) + "</div>")
    if tx:
        out.append('<div class="tab hide" data-tab="vars">' + _variants_html(d) + "</div>")
    out.append('<div class="note info">' + L(
        "Pozycje i złącza są liczone od 1 („X|X+1” = między ostatnią bazą egzonu a pierwszą "
        "bazą następnego). Złącze ekson–ekson ogranicza, ale nie wyklucza amplifikacji gDNA — "
        "kontrole −RT i NTC są obowiązkowe.",
        "Positions and junctions are counted from 1 (“X|X+1” = between the last base of an exon "
        "and the first base of the next). An exon–exon junction limits, but does not exclude, gDNA "
        "amplification — −RT and NTC controls are mandatory.") + "</div>")
    return "".join(out)


def _status_state(s: str, bad_prefix: str) -> str:
    """The state of a check: green only at "ok", red at a known problem, amber
    when something could not be checked."""
    return "ok" if s == "ok" else ("bad" if s.startswith(bad_prefix) else "warn")


def _checks_cell(p: dict) -> str:
    """Three checks in one cell: RNA (off-target), gDNA, SNP — a marker and a
    colour, the full description in the tooltip."""
    out = []
    for name, st, bad in (("RNA", p.get("offtarget_status", ""), "offtarget"),
                          ("gDNA", p.get("gdna_status", ""), "gDNA"),
                          ("SNP", p.get("snp_status") or "not_run", "snp3")):
        state = _status_state(st, bad)
        out.append(f'<span class="ck {state}" title="{esc(name + ": " + st_label(st))}">'
                   f'<b>{"✓" if state == "ok" else ("✕" if state == "bad" else "?")}</b>'
                   f'{name}</span>')
    return "".join(out)


def _summary_view(items: List[dict], mode: str) -> str:
    ok = [d for d in items if d.get("status") == "ok"]
    pan = mode == "pan"
    kp = [(L("Geny", "Genes"), len(items)), (L("Z parami", "With pairs"), len(ok)),
          (L("Z parą pan-izoformową", "With pan-isoform pair") if pan
           else L("Z parą specyficzną", "With specific pair"),
           sum(1 for d in ok if d.get("n_specific"))),
          (L("Z parą rekomendowaną", "With recommended pair"),
           sum(1 for d in ok if d.get("n_recommended")))]
    kpis = '<div class="kpis">' + "".join(
        f'<div class="kpi{" accent" if i == 3 else ""}"><div class="k">{k}</div>'
        f'<div class="v">{v}</div></div>' for i, (k, v) in enumerate(kp)) + "</div>"
    th = "".join(f"<th>{h}</th>" for h in (
        L("Gen", "Gene"), L("Wariant / ref.", "Variant / ref."), "Forward 5′→3′", "Reverse 5′→3′",
        "bp", L("Ochrona gDNA", "gDNA protection"), L("Kryterium", "Criterion"),
        L("Kontrole", "Checks")))
    rows = []
    for d0 in items:
        d = _loc(d0)
        p = (d.get("pairs") or [None])[0]
        sym = esc(d.get("symbol"))
        if p:
            rows.append(
                f'<tr class="s-{_state(p)} go" data-go="{sym}"><td><b>{sym}</b></td>'
                f'<td class="mono">{esc(d.get("main_accession"))}</td>'
                f'<td class="seq">{esc(p["left_seq"])}</td><td class="seq">{esc(p["right_seq"])}</td>'
                f'<td>{p["product_size"]}</td><td>{_jk_chip(p)}</td>'
                f'<td>{_chip(p.get("spec_text", ""), "ok" if p.get("spec_ok") else "bad")}</td>'
                f'<td>{_checks_cell(p)}</td></tr>')
        else:
            rows.append(f'<tr class="s-bad go" data-go="{sym}"><td><b>{sym}</b></td>'
                        f'<td class="mono">{esc(d.get("main_accession"))}</td>'
                        f'<td colspan="6" class="muted small">{esc(d.get("note"))}</td></tr>')
    return (f'<h1>{L("Podsumowanie", "Summary")}</h1><div class="sub">'
            f'{esc(strategy_label(mode))}</div>' + kpis
            + f'<h2>{L("Najlepsza para każdego genu", "Best pair of each gene")}</h2>'
            + '<p class="lead screen">' + L("Kliknij gen, aby zobaczyć szczegóły.",
                                     "Click a gene to see the details.") + "</p>"
            + f'<div class="tbl"><table><thead><tr>{th}</tr></thead><tbody>{"".join(rows)}'
            '</tbody></table></div><div class="legend">'
            + _chip(L("rekomendowana", "recommended"), "ok")
            + _chip(L("spełnia kryterium strategii, off-target/gDNA niesprawdzone lub wykryte",
                      "meets the strategy criterion, off-target/gDNA not checked or detected"),
                    "warn")
            + _chip(L("nie spełnia kryterium strategii", "does not meet the strategy criterion"),
                    "bad") + "</div>")


def _sybr_html(sy: Optional[dict]) -> str:
    """SYBR multiplex: whether the genes' products can be told apart by the melt
    curve."""
    if not sy:
        return ""
    md = sy.get("min_dtm", 3.0)

    def table(rows, title):
        rows = sorted(rows, key=lambda r: r["tm"])
        trs = []
        for i, r in enumerate(rows):
            gaps = []
            for j in (i - 1, i + 1):
                if 0 <= j < len(rows):
                    gaps.append(min(abs(a - b) for a in r["peaks"] for b in rows[j]["peaks"]))
            g = min(gaps) if gaps else None
            chip = "" if g is None else _chip(f"Δ {g:.1f} °C", "ok" if g >= md else "bad")
            pk = ", ".join(f"{t:.1f}" for t in r["peaks"])
            trs.append(f'<tr><td><b>{esc(r["gene"])}</b></td><td>#{r.get("rank")}'
                       + (" " + _chip(L("rekom.", "recom."), "ok") if r.get("recommended") else "")
                       + f'</td><td>{r.get("size") or ""} bp</td><td>{pk} °C'
                       + (f' <span class="muted small">({L("kilka pików", "several peaks")})</span>'
                          if len(r["peaks"]) > 1 else "")
                       + f'</td><td>{chip}</td></tr>')
        th = "".join(f"<th>{h}</th>" for h in (L("Gen", "Gene"), L("Para", "Pair"),
                                                L("Amplikon", "Amplicon"),
                                                L("Przewidywana Tm topnienia", "Predicted melt Tm"),
                                                L("Odstęp od sąsiada", "Gap to neighbour")))
        return (f'<h3>{title}</h3><div class="tbl"><table><thead><tr>{th}</tr></thead>'
                f'<tbody>{"".join(trs)}</tbody></table></div>')

    cur_gap, best_gap = sy.get("current_gap"), sy.get("best_gap")
    ok_now = cur_gap is not None and cur_gap >= md
    if ok_now:
        verdict = _chip(L(f"rozdzielne: najmniejszy odstęp {cur_gap:.1f} °C",
                          f"resolvable: smallest gap {cur_gap:.1f} °C"), "ok")
    else:
        verdict = _chip(L(f"za blisko: najmniejszy odstęp {cur_gap:.1f} °C (< {md:.0f} °C)",
                          f"too close: smallest gap {cur_gap:.1f} °C (< {md:.0f} °C)"), "bad")
    out = (f'<h2>{L("Multipleks SYBR — rozdział po krzywej topnienia", "SYBR multiplex — separation by melt curve")}</h2>'
           f'<p class="muted">{_ref_links_html(L(f"W multipleksie z barwnikiem SYBR Green produkty genów rozróżnia się tylko po Tm topnienia. Program porównuje przewidywane piki topnienia; wymagany odstęp: ≥ {md:.0f} °C. Ririe i in. rozróżniali produkty różniące się o mniej niż 2 °C (pomiar), ale przewidywana Tm ma niepewność rzędu 2–3 °C — dlatego próg jest ostrożniejszy.", f"In a SYBR Green multiplex the genes’ products are distinguished only by melt Tm. The program compares the predicted melt peaks; required gap: ≥ {md:.0f} °C. Ririe et al. distinguished products differing by less than 2 °C (measured), but the predicted Tm has an uncertainty of about 2–3 °C — hence the more cautious threshold.") + " [18] [45]")}</p>')
    if sy.get("probes"):
        out += (f'<div class="note">{L("Pary mają sondy — w multipleksie z sondami produkty rozróżnia barwnik sondy, a nie krzywa topnienia; ta sekcja dotyczy tylko wersji z SYBR Green.", "The pairs have probes — in a probe multiplex the products are told apart by the probe dye, not by the melt curve; this section applies only to a SYBR Green version.")}</div>')
    out += f'<p>{verdict}</p>' + table(sy.get("current") or [], L("Obecny wybór (najlepsza para genu)", "Current choice (best pair per gene)"))
    best = sy.get("best")
    if best and best_gap is not None and (cur_gap is None or best_gap > cur_gap + 0.05):
        changed = [b for b, c in zip(best, sy.get("current") or []) if b.get("rank") != c.get("rank")]
        ch = ", ".join(f'{esc(b["gene"])} → #{b["rank"]}' for b in changed)
        kind = "ok" if best_gap >= md else "warn"
        out += (f'<p>{_chip(L(f"lepszy zestaw: najmniejszy odstęp {best_gap:.1f} °C", f"better set: smallest gap {best_gap:.1f} °C"), kind)} '
                f'{L("Zmień pary", "Change pairs")}: {ch}</p>'
                + table(best, L("Proponowany zestaw (pary rekomendowane, bez dimerów między genami)", "Proposed set (recommended pairs, no dimers between genes)")))
    elif sy.get("searched") and not ok_now:
        if best is None:
            out += f'<div class="note">{L("Żadna kombinacja par rekomendowanych nie jest wolna od dimerów między genami.", "No combination of recommended pairs is free of dimers between genes.")}</div>'
        else:
            out += f'<div class="note">{L("Wśród par rekomendowanych nie ma zestawu z większym odstępem — rozdziel geny na osobne reakcje, użyj sond albo zaprojektuj dłuższy / krótszy amplikon dla jednego z genów (np. inny zakres długości amplikonu).", "Among the recommended pairs there is no set with a larger gap — split the genes into separate reactions, use probes or design a longer / shorter amplicon for one of the genes (e.g. another amplicon length range).")}</div>'
    out += (f'<ul class="muted small">'
            f'<li>{L("Jeden barwnik = jeden sygnał: Cq w multipleksie SYBR to suma wszystkich produktów, więc nie mierzy ilości każdego genu osobno. Krzywa topnienia pokazuje, które produkty powstały (wykrywanie); do ilościowego oznaczania kilku genów w jednej reakcji potrzebne są sondy z różnymi barwnikami.", "One dye = one signal: the Cq in a SYBR multiplex is the sum of all products, so it does not measure each gene separately. The melt curve shows which products formed (detection); to quantify several genes in one reaction you need probes with different dyes.")}</li>'
            f'<li>{_ref_links_html(L("SYBR Green może wiązać się preferencyjnie z produktem o wyższej zawartości GC i dłuższym — drugi produkt bywa wtedy niewidoczny na krzywej topnienia; sprawdź każdy test osobno i razem (także na żelu) [46].", "SYBR Green can bind preferentially to the product with higher GC content and greater length — the other product may then be invisible on the melt curve; test each assay alone and together (also on a gel) [46]."))}</li>'
            f'<li>{L("Dimery starterów topnieją zwykle niżej niż produkty — sprawdź NTC.", "Primer dimers usually melt lower than products — check the NTC.")}</li></ul>')
    return out


def _compat_html(data: Optional[dict]) -> str:
    """The compatibility of primers from different genes (a multiplex / one
    plate)."""
    head = (f'<h1>{L("Zgodność starterów w projekcie", "Primer compatibility in the project")}</h1>'
            f'<p class="lead">{L("Czy startery (i sondy) różnych genów tworzą między sobą dimery — ważne przy multipleksie i przy wspólnym mastermiksie na jednej płytce. Dla każdego genu brana jest najlepsza para; dimer = heterodimer (model termodynamiczny Primer3/SantaLucia), dimer 3′ = dimer zakotwiczony na końcu 3′, który polimeraza może wydłużyć. Warunki z karty mastermiksu projektu.", "Whether the primers (and probes) of different genes form dimers with each other — important for multiplexing and for a shared master mix on one plate. The best pair of each gene is used; dimer = heterodimer (Primer3/SantaLucia thermodynamic model), 3′ dimer = a dimer anchored at the 3′ end that the polymerase can extend. Conditions from the project master-mix card.")} [3] [4] [27]</p>')
    if data is None:
        return head + (f'<div class="note">{L("Zgodność jest liczona podczas projektowania — przelicz projekt, aby ją zobaczyć.", "Compatibility is computed during design — recompute the project to see it.")}</div>')
    genes = data.get("genes") or []
    if len(genes) < 2:
        return head + f'<div class="note">{L("Potrzebne są co najmniej dwa geny z parami.", "At least two genes with pairs are needed.")}</div>'
    md, me = data.get("max_dimer_tm"), data.get("max_end_tm")
    worst = data.get("worst") or {}
    kp = [(L("Geny", "Genes"), len(genes)), (L("Sprawdzone oddziaływania", "Interactions checked"), data.get("n_checked", 0)),
          (L("Przekroczone progi", "Thresholds exceeded"), data.get("flagged", 0))]
    kpis = "".join(f'<div class="kpi"><div class="k">{k}</div><div class="v">{v}</div></div>' for k, v in kp)
    th = "<th></th>" + "".join(f"<th>{esc(g)}</th>" for g in genes)
    trs = []
    for ga in genes:
        cells = []
        for gb in genes:
            if ga == gb:
                cells.append('<td class="muted">—</td>')
                continue
            m = worst.get("|".join(sorted((ga, gb))))
            if m is None:
                cells.append("<td>—</td>")
                continue
            kind = "bad" if m > 0 else ("warn" if m > -5 else "ok")
            txt = (L("przekroczony", "exceeded") + f" +{m:.0f} °C") if m > 0 else \
                  (L("zapas", "margin") + f" {abs(m):.0f} °C")
            cells.append(f"<td>{_chip(txt, kind)}</td>")
        trs.append(f"<tr><th>{esc(ga)}</th>{''.join(cells)}</tr>")
    rows = []
    for r in (data.get("pairs") or [])[:60]:
        kind = "bad" if r.get("flag") else "ok"
        rows.append(f'<tr><td class="mono">{esc(r["a"])}</td><td class="mono">{esc(r["b"])}</td>'
                    f'<td>{r["dimer_tm"]:.0f} °C</td><td>{r["end_tm"]:.0f} °C</td>'
                    f'<td>{_chip(", ".join(r["flag"]) if r.get("flag") else "OK", kind)}</td></tr>')
    th2 = "".join(f"<th>{h}</th>" for h in (L("Oligo A", "Oligo A"), L("Oligo B", "Oligo B"),
                                             "Dimer Tm", L("Dimer 3′ Tm", "3′ dimer Tm"), "Status"))
    return (head + f'<div class="kpis">{kpis}</div>'
            f'<p class="muted small">{L("Progi profilu", "Profile thresholds")} „{esc(data.get("profile", ""))}”: '
            f'dimer ≤ {md} °C, dimer 3′ ≤ {me} °C.</p>'
            f'<h2>{L("Geny × geny (najgorsze oddziaływanie)", "Genes × genes (worst interaction)")}</h2>'
            f'<div class="tbl"><table><thead><tr>{th}</tr></thead><tbody>{"".join(trs)}</tbody></table></div>'
            + _sybr_html(data.get("sybr"))
            + f'<h2>{L("Najsilniejsze oddziaływania", "Strongest interactions")}</h2>'
            f'<div class="tbl"><table><thead><tr>{th2}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'
            + f'<p class="muted small">{L("Przy przekroczeniu: rozdziel geny na osobne reakcje albo wybierz dla jednego z nich inną parę (zakładka „Wszystkie pary”). Multipleks zawsze wymaga sprawdzenia doświadczalnego (wydajność każdego testu osobno i razem).", "When exceeded: split the genes into separate reactions or choose another pair for one of them (tab “All pairs”). Multiplexing always needs experimental verification (efficiency of each assay alone and together).")}</p>')


# ══════════════════════════════════════════════════════════════════════════════
#  THE ANALYSES OF THE EXTRA TOOLS IN THE PROJECT REPORT
# ══════════════════════════════════════════════════════════════════════════════
#: the labels of the result fields: key -> (Polish, English[, unit]). The keys are
#: shared
#: across the tools (seq, tm, gc...), so one map is enough for all five.
FIELD_LABELS = {
    "seq": ("Sekwencja", "Sequence"),
    "kind": ("Rodzaj", "Type"),
    "name": ("Nazwa", "Name"),
    "len": ("Długość", "Length", "nt"),
    "length": ("Długość", "Length", "nt"),
    "gc": ("GC", "GC", "%"),
    "gc_end5": ("G/C na końcu 5′", "G/C at the 5′ end"),
    "tm": ("Tm", "Tm", "°C"),
    "tm_lab": ("Tm w warunkach reakcji", "Tm in reaction conditions", "°C"),
    "tm_p3": ("Tm (Primer3)", "Tm (Primer3)", "°C"),
    "tm_anneal": ("Tm części wiążącej", "Tm of the annealing part", "°C"),
    "tm_full": ("Tm całego startera", "Tm of the whole primer", "°C"),
    "hairpin": ("Spinka", "Hairpin", "°C"),
    "hairpin_tm": ("Spinka", "Hairpin", "°C"),
    "hairpin_dg": ("Spinka ΔG", "Hairpin ΔG", "kcal/mol"),
    "hairpin_struct": ("Struktura spinki", "Hairpin structure"),
    "homodimer": ("Homodimer", "Homodimer", "°C"),
    "homodimer_tm": ("Homodimer", "Homodimer", "°C"),
    "homodimer_dg": ("Homodimer ΔG", "Homodimer ΔG", "kcal/mol"),
    "homodimer_struct": ("Struktura homodimeru", "Homodimer structure"),
    "end_dimer_tm": ("Dimer końca 3′", "3′-end dimer", "°C"),
    "end_dimer_dg": ("Dimer końca 3′ ΔG", "3′-end dimer ΔG", "kcal/mol"),
    "heterodimer": ("Heterodimer", "Heterodimer", "°C"),
    "heterodimer_tm": ("Heterodimer", "Heterodimer", "°C"),
    "end_stability": ("Stabilność końca 3′", "3′-end stability", "kcal/mol"),
    "runs": ("Najdłuższy ciąg tej samej zasady", "Longest single-base run"),
    "profile": ("Profil", "Profile"),
    "thresholds": ("Progi oceny", "Assessment thresholds"),
    "lab": ("Warunki reakcji", "Reaction conditions"),
    "struct_cond": ("Struktury liczone w", "Structures computed in"),
    "mv_conc": ("Jony jednowartościowe", "Monovalent ions", "mM"),
    "dv_conc": ("Mg²⁺", "Mg²⁺", "mM"),
    "dntp_conc": ("dNTP", "dNTP", "mM"),
    "dna_conc": ("Starter", "Primer", "nM"),
    "lab_mv": ("Jony jednowartościowe", "Monovalent ions", "mM"),
    "lab_mg": ("Mg²⁺", "Mg²⁺", "mM"),
    "lab_dntp": ("dNTP", "dNTP", "mM"),
    "lab_primer_nm": ("Starter", "Primer", "nM"),
    # klonowanie
    "orf": ("Otwarta ramka odczytu", "Open reading frame"),
    "aa": ("Reszty aminokwasowe", "Amino-acid residues"),
    "stop": ("Kodon stop", "Stop codon"),
    "partial": ("Niepełna", "Partial"),
    "start": ("Początek", "Start"),
    "end": ("Koniec", "End"),
    "strand": ("Nić", "Strand"),
    "guard": ("Zasady ochronne", "Protective bases"),
    "site": ("Miejsce enzymu", "Enzyme site"),
    "fill": ("Dopełnienie ramki", "Frame fill"),
    "extra": ("Własny ogon", "Own tail"),
    "anneal": ("Część wiążąca", "Annealing part"),
    "enzyme": ("Enzym", "Enzyme"),
    "product": ("Produkt", "Product"),
    "product_len": ("Długość produktu", "Product length", "bp"),
    "insert_len": ("Długość wstawki", "Insert length", "bp"),
    "keep_stop": ("Kodon stop zachowany", "Stop codon kept"),
    "guard_n": ("Zasad ochronnych", "Protective bases"),
    "internal_sites": ("Miejsca enzymu wewnątrz", "Enzyme sites inside"),
    "sanger": ("Plan sekwencjonowania", "Sequencing plan"),
    "F": ("Starter F", "Primer F"),
    "R": ("Starter R", "Primer R"),
    "M": ("Metylowany", "Methylated"),
    "U": ("Niemetylowany", "Unmethylated"),
    # metylacja
    "cpg": ("Dinukleotydy CpG", "CpG dinucleotides"),
    "cpg_end": ("CpG na końcu 3′", "CpG at the 3′ end"),
    "islands": ("Wyspy CpG", "CpG islands"),
    "oe": ("CpG obserwowane / oczekiwane", "CpG observed / expected"),
    "converted": ("Sekwencja po konwersji", "Sequence after conversion"),
    "from": ("Numeracja od", "Numbering from"),
    "assays": ("Oznaczenia", "Assays"),
    "pairs": ("Pary starterów", "Primer pairs"),
    "score": ("Ocena", "Score"),
    "dtm": ("Różnica Tm", "Tm difference", "°C"),
    "end_match": ("Dopasowanie końca", "End match", "°C"),
    "end_other": ("Dopasowanie do drugiego allelu", "Match to the other allele", "°C"),
    # dPCR
    "positives": ("Partycje dodatnie", "Positive partitions"),
    "partitions": ("Partycje analizowane", "Partitions analysed"),
    "partition_nl": ("Objętość partycji", "Partition volume", "nL"),
    "fraction": ("Udział dodatnich", "Fraction positive"),
    "dilution": ("Rozcieńczenie", "Dilution", "×"),
    "lambda": ("λ (kopii na partycję)", "λ (copies per partition)"),
    "lambda_ci": ("λ — przedział ufności 95 %", "λ — 95 % confidence interval"),
    "copies_per_ul": ("Stężenie", "Concentration", "@copies"),
    "copies_per_ul_sample": ("Stężenie w próbce", "Concentration in the sample", "@copies"),
    "ci": ("Przedział ufności 95 %", "95 % confidence interval"),
    "cv": ("Współczynnik zmienności", "Coefficient of variation", "%"),
    "sample_ul": ("Próbka w reakcji", "Sample in the reaction", "µL"),
    "rows": ("Rozważone rozcieńczenia", "Dilutions considered"),
    "best": ("Najlepsze rozcieńczenie", "Best dilution"),
    "in_range": ("W zakresie najmniejszej niepewności", "Within the lowest-uncertainty range"),
    "safe": ("Enzymy, które nie tną", "Enzymes that do not cut"),
    "cutting": ("Enzymy, które tną", "Enzymes that cut"),
    "unknown": ("Enzymy nierozpoznane", "Enzymes not recognised"),
    "n": ("Liczba cięć", "Number of cuts"),
    "pos": ("Pozycje cięć", "Cut positions"),
    "notes": ("Uwagi", "Notes"),
    "errors": ("Czego nie udało się zaprojektować", "What could not be designed"),
    "alleles": ("Allele", "Alleles"),
    "rs": ("Numer rs", "rs number"),
    "mismatch": ("Celowe drugie niedopasowanie", "Deliberate second mismatch"),
    "kinds": ("Oznaczenia", "Assays"),
    "limits": ("Zakresy długości", "Size ranges"),
    "organism": ("Organizm", "Organism"),
    "query": ("Zapytanie", "Query"),
    "text": ("Wklejona sekwencja", "Pasted sequence"),
    "seqs": ("Sekwencje", "Sequences"),
    "oligos": ("Oligonukleotydy", "Oligonucleotides"),
    "pair": ("Para", "Pair"),
    "expected": ("Spodziewane stężenie", "Expected concentration", "@copies"),
    "plan_sample": ("Próbka w reakcji", "Sample in the reaction", "µL"),
    "primers": ("Startery", "Primers"),
    "coverage": ("Pokrycie odczytami", "Read coverage"),
    "gaps": ("Luki w pokryciu", "Coverage gaps"),
    "amplicon": ("Amplikon", "Amplicon"),
    "read_usable": ("Użyteczny odczyt", "Usable read", "nt"),
    "both_strands": ("Obie nici", "Both strands"),
    "keep_frame": ("Ramka odczytu zachowana", "Reading frame kept"),
    "enz_f": ("Enzym przy F", "Enzyme at F"),
    "enz_r": ("Enzym przy R", "Enzyme at R"),
    "extra_f": ("Własny ogon F", "Own tail F"),
    "extra_r": ("Własny ogon R", "Own tail R"),
}

#: fields shown as a text drawing rather than as a value in a row
_STRUCT_KEYS = ("hairpin_struct", "homodimer_struct", "end_dimer_struct",
                "heterodimer_struct", "struct")
_SEQ_CHARS = set("ACGTUNRYKMSWBDHV")


def field_label(key: str) -> str:
    """The field name in plain words; unknown keys stay as they are in the file."""
    lab = FIELD_LABELS.get(key)
    return L(lab[0], lab[1]) if lab else key.replace("_", " ")


#: values that are a marking rather than data — the file keeps the key, the report
#: a word
_VALUES = {
    "restrykcyjny": ("restrykcyjny", "strict"),
    "standard": ("standardowy", "standard"),
    "primer": ("starter", "primer"),
    "probe": ("sonda", "probe"),
    "lab": ("warunkach reakcji", "reaction conditions"),
    "p3": ("warunkach Primer3", "Primer3 conditions"),
    "top": ("górna", "top"),
    "bottom": ("dolna", "bottom"),
    "conc": ("stężenie", "concentration"),
    "concentration": ("stężenie", "concentration"),
    "plan": ("plan rozcieńczeń", "dilution plan"),
    "digest": ("dobór enzymu do trawienia", "choice of digestion enzyme"),
    "arms": ("ARMS", "ARMS"),
    "tetra": ("tetra-ARMS", "tetra-ARMS"),
    "hrm": ("HRM", "HRM"),
    "bsp": ("BSP", "BSP"),
    "msp": ("MSP", "MSP"),
    "mshrm": ("MS-HRM", "MS-HRM"),
}

#: units that are a word rather than a symbol — they have to change with the language
_UNIT_WORDS = {"@copies": ("kopii/µL", "copies/µL")}


def _unit(key: str) -> str:
    lab = FIELD_LABELS.get(key)
    u = lab[2] if lab and len(lab) > 2 else ""
    w = _UNIT_WORDS.get(u)
    return L(w[0], w[1]) if w else u


def _is_seq(v) -> bool:
    return (isinstance(v, str) and len(v) >= 8
            and set(v.upper()) <= _SEQ_CHARS)


def _num(v) -> str:
    if isinstance(v, bool):
        return L("tak", "yes") if v else L("nie", "no")
    if isinstance(v, float):
        if abs(v) < 1000:
            return f"{v:.2f}".rstrip("0").rstrip(".")
        return f"{v:,.0f}".replace(",", "\u202f")   # a narrow space: in Polish a comma
    if isinstance(v, int) and abs(v) >= 10000:       # marks the decimal part
        return f"{v:,}".replace(",", "\u202f")
    return str(v)


def _scalar_html(key, v) -> str:
    """One value: a sequence in monospace, a number with its unit, true/false as a
    word."""
    if _is_seq(v):
        body = esc(v) if len(v) < 12 else f"5′-{esc(v)}-3′"
        return f'<span class="mono">{body}</span>'
    unit = _unit(key)
    if isinstance(v, str):
        known = _VALUES.get(v)
        txt = esc(L(known[0], known[1]) if known else tr(_num(v)))
    else:
        txt = esc(_num(v))
    return f"{txt} {esc(unit)}".strip() if unit and not isinstance(v, bool) else txt


def _scalar(v) -> bool:
    return isinstance(v, (str, int, float, bool)) or v is None


def _empty(v) -> bool:
    return v is None or v == "" or v == [] or v == {}


def _notes_html(key, items) -> str:
    cls = "notes" if key == "errors" else "notes warn"
    return ('<ul class="%s">' % cls
            + "".join(f"<li>{_ref_links_html(esc(str(x)))}</li>" for x in items)
            + "</ul>")


def _struct_html(items) -> str:
    txt = "\n".join(str(x) for x in items) if isinstance(items, (list, tuple)) else str(items)
    return f'<pre class="struct">{esc(txt)}</pre>'


def _rows_table(key, rows) -> str:
    """A list of identical dicts — a table, because that is how it reads, not a
    list."""
    cols = list(rows[0].keys())
    head = "".join(f"<th>{esc(field_label(c))}</th>" for c in cols)
    body = ""
    for r in rows:
        tds = "".join(f"<td>{_scalar_html(c, r.get(c)) if not _empty(r.get(c)) else '—'}</td>"
                      for c in cols)
        body += f"<tr>{tds}</tr>"
    return f'<div class="tbl"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def _table_able(v) -> bool:
    return (isinstance(v, list) and len(v) >= 2 and all(isinstance(r, dict) for r in v)
            and all(set(r) == set(v[0]) for r in v)
            and all(_scalar(x) or isinstance(x, (list, tuple)) and all(_scalar(y) for y in x)
                    for r in v for x in r.values()))


def obj_html(obj, level: int = 3) -> str:
    """A tool result as readable sections: values as key-value pairs, nested parts
    as subsections, lists of identical items as tables."""
    if not isinstance(obj, dict):
        return _scalar_html("", obj) if _scalar(obj) else ""
    flat, deep = [], []
    for k, v in obj.items():
        if _empty(v):
            continue
        if k in _STRUCT_KEYS:
            deep.append((k, _struct_html(v)))
        elif k in ("notes", "errors") and isinstance(v, (list, tuple)):
            deep.append((k, _notes_html(k, v)))
        elif _scalar(v):
            flat.append((k, _scalar_html(k, v)))
        elif isinstance(v, (list, tuple)) and all(_scalar(x) for x in v):
            flat.append((k, ", ".join(_scalar_html(k, x) for x in v)))
        elif _table_able(v):
            deep.append((k, _rows_table(k, list(v))))
        elif isinstance(v, dict):
            deep.append((k, obj_html(v, min(level + 1, 5))))
        elif isinstance(v, (list, tuple)):
            many = len(v) > 1
            deep.append((k, "".join(
                '<div class="sub">'
                + (f'<div class="subh">{esc(field_label(k))} {i + 1}</div>' if many else "")
                + (obj_html(x, min(level + 1, 5)) if isinstance(x, dict)
                   else _scalar_html(k, x))
                + "</div>" for i, x in enumerate(v))))
    out = ""
    if flat:
        out += ('<dl class="kv">'
                + "".join(f"<dt>{esc(field_label(k))}</dt><dd>{v}</dd>" for k, v in flat)
                + "</dl>")
    h = f"h{min(level, 5)}"
    for k, body in deep:
        out += f"<{h}>{esc(field_label(k))}</{h}>{body}"
    return out


def analysis_html(env: dict) -> str:
    """One stored analysis of an extra tool in the project report."""
    from gyracore_primer.assays import results as R
    tool = env.get("tool", "")
    name = R.TOOLS.get(tool, (tool, tool))[1 if i18n.LANG == "en" else 0]
    raw = env.get("label") or ""
    known = _VALUES.get(raw)
    label = L(known[0], known[1]) if known else raw
    head = f"{esc(name)}" + (f" — {esc(label)}" if label else "")
    meta = " · ".join(x for x in (
        esc(env.get("saved", "")), esc(env.get("program", "")),
        L("analiza odtwarzalna: plik zawiera wejście, ustawienia i wersje narzędzi",
          "reproducible analysis: the file holds the input, the settings and the tool versions"))
        if x)
    inp = env.get("input") or {}
    settings = env.get("settings") or {}
    body = f"<h1>{head}</h1><div class=\"sub\">{meta}</div>"
    body += f'<h2>{L("Wejście", "Input")}</h2>' + (obj_html(inp, 3) or
                                                   '<p class="muted">—</p>')
    if settings:
        body += f'<h2>{L("Ustawienia", "Settings")}</h2>{obj_html(settings, 3)}'
    body += f'<h2>{L("Wynik", "Result")}</h2>{obj_html(env.get("result") or {}, 3)}'
    chain = env.get("toolchain") or {}
    if chain:
        body += (f'<h2>{L("Narzędzia", "Toolchain")}</h2>'
                 + '<dl class="kv">'
                 + "".join(f"<dt>{esc(k)}</dt><dd>{esc(str(v))}</dd>"
                           for k, v in chain.items() if v)
                 + "</dl>")
    refs = env.get("references") or []
    if refs:
        body += (f'<h2>{L("Źródła", "References")}</h2>'
                 f'<ol class="refs" style="list-style:none;padding-left:0">'
                 f'{_refs_list_html(refs)}</ol>')
    return body


def _bi(pl: str, en: str, keep: str) -> str:
    """A label in both languages — for the places outside the panes (the top bar)
    that also have to switch together with the rest of the report."""
    return "".join(f'<span class="tl{"" if x == keep else " hide"}" data-lang="{x}">'
                   f"{esc(t)}</span>" for x, t in (("pl", pl), ("en", en)))


def _nav_leaf(view: str, label: str, extra: str = "") -> str:
    return f'<button class="nav" data-view="{esc(view)}"{extra}>{label}</button>'


def _design_branch(mode: str, items: List[dict], dirs: Optional[Dict[str, str]],
                   is_open: bool = True):
    """The branch of one strategy in the tree: the summary, the genes, the
    documentation — and its views."""
    name = {"main": L("Wariant główny", "Main variant"),
            "pan": L("Pan-izoformowa", "Pan-isoform")}.get(mode, mode)
    leaves = [_nav_leaf(f"d/{mode}/summary", "▦ " + L("Podsumowanie", "Summary")),
              f'<input class="search" placeholder="{L("Szukaj genu…", "Find a gene…")}">']
    for d in items:
        p = (d.get("pairs") or [None])[0]
        st = _state(p) if p else "bad"
        sym = esc(d.get("symbol"))
        leaves.append(f'<button class="nav gene" data-view="d/{mode}/g/{sym}" '
                      f'data-name="{sym.lower()}"><span class="dot {st}"></span>{sym}'
                      f'<span class="gm">'
                      f'{(str(p["product_size"]) + " bp") if p else "—"}</span></button>')
    leaves.append(f'<div class="grp">{L("Dokumentacja", "Documentation")}</div>')
    leaves.append(_nav_leaf(f"d/{mode}/miqe", "▤ " + L("Tabela MIQE", "MIQE table")))
    leaves.append(_nav_leaf(f"d/{mode}/compat",
                            "⇄ " + L("Zgodność starterów", "Primer compatibility")))
    leaves.append(_nav_leaf(f"d/{mode}/methods",
                            "ⓘ " + L("Metodyka i źródła", "Methods & references")))
    branch = (f'<details{" open" if is_open else ""}><summary>{esc(name)}'
              f'<span class="n">{len(items)}</span></summary>'
              f'<div class="leaves">{"".join(leaves)}</div></details>')
    views = [(f"d/{mode}/summary", _summary_view(items, mode))]
    views += [(f'd/{mode}/g/{esc(d.get("symbol"))}', _gene_view(d)) for d in items]
    views.append((f"d/{mode}/miqe", _miqe_html(items, links=False)))
    try:
        from gyracore_primer.engine import compat
        cdata = compat.get(items, (dirs or {}).get(mode))
    except Exception:                                        # noqa: BLE001
        cdata = None
    views.append((f"d/{mode}/compat", _compat_html(cdata)))
    try:
        from gyracore_primer.data import provenance
        recs = provenance.load_project((dirs or {}).get(mode) or "")
    except Exception:                                        # noqa: BLE001
        recs = []
    views.append((f"d/{mode}/methods",
                  _sources_html(recs) + (_methods_html(_loc(items[0])) if items else "")))
    return branch, views


def _tool_branches(analyses: Optional[Dict[str, List[dict]]]):
    """The branches of the extra tools — every analysis is its own point of the
    tree."""
    from gyracore_primer.assays import results as R
    branches, views = [], []
    for tool in R.TOOLS:
        envs = (analyses or {}).get(tool) or []
        if not envs:
            continue
        name = R.TOOLS[tool][1 if i18n.LANG == "en" else 0]
        leaves = []
        for i, env in enumerate(envs):
            when = str(env.get("saved", ""))
            raw = env.get("label") or ""
            known = _VALUES.get(raw)
            lab = (L(known[0], known[1]) if known else raw) or when[:16] or f"#{i + 1}"
            leaves.append(f'<button class="nav" data-view="t/{tool}/{i}">{esc(lab)}'
                          f'<span class="gm">{esc(when[:10])}</span></button>')
            views.append((f"t/{tool}/{i}", analysis_html(env)))
        branches.append(
            f'<details open><summary>{esc(name)}<span class="n">{len(envs)}</span></summary>'
            f'<div class="leaves">{"".join(leaves)}</div></details>')
    return branches, views


def plural(n: int, one: str, few: str, many: str) -> str:
    """Inflection by number: 1 gene, 2–4 genes, 5 genes."""
    if n == 1:
        return one
    if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14):
        return few
    return many


def _cover_html(title: str, icon: str, lines) -> str:
    """The title page — visible only in print (PDF). The disclaimer has to be on
    the first page of every report that leaves the program."""
    return (f'<div class="cover"><img src="{icon}" alt="">'
            f'<div class="ct">{APP_NAME} {APP_VERSION}</div>'
            f"<h1>{esc(title)}</h1>"
            + "".join(f'<div class="cs">{esc(x)}</div>' for x in lines if x)
            + '<div class="note warn">'
            + L("Wyniki in silico. Program nie zastępuje walidacji laboratoryjnej — każdą parę "
                "starterów należy sprawdzić doświadczalnie (MIQE). Twórca programu nie ponosi "
                "odpowiedzialności za wyniki eksperymentów.",
                "In silico results. The program does not replace laboratory validation — every "
                "primer pair must be verified experimentally (MIQE). The author of the program "
                "accepts no liability for experimental results.")
            + "</div></div>")


def _project_pane(modes: Dict[str, List[dict]], order: List[str],
                  analyses: Optional[Dict[str, List[dict]]],
                  dirs: Optional[Dict[str, str]], title: str, icon: str, gen: str,
                  data: Optional[dict] = None,
                  linked: Optional[List[dict]] = None) -> str:
    """One language version of the report: the tree on the left, the views on the
    right."""
    tree, views = [], []
    dbr, dviews = [], []
    for m in order:
        b, v = _design_branch(m, modes[m], dirs, is_open=(m == order[0]))
        dbr.append(b)
        dviews += v
    if dbr:
        tree.append(f'<details open class="top1"><summary>'
                    f'{L("Projektowanie starterów", "Primer design")}</summary>'
                    f'<div class="leaves">{"".join(dbr)}</div></details>')
        views += dviews
    tbr, tviews = _tool_branches(analyses)
    for b in tbr:
        tree.append(f'<div class="top1 tool">{b}</div>')
    views += tviews
    n_genes = len({d.get("symbol") for m in order for d in modes[m]})
    n_an = sum(len(v or []) for v in (analyses or {}).values())
    vhtml = "".join(f'<div class="view{"" if i == 0 else " hide"}" data-view="{esc(v)}">{h}</div>'
                    for i, (v, h) in enumerate(views))
    lines = [f'{L("Raport projektu", "Project report")} · {gen}',
             f'{n_genes} '
             f'{L(plural(n_genes, "gen", "geny", "genów"), plural(n_genes, "gene", "genes", "genes"))}'
             f' · {n_an} '
             f'{L(plural(n_an, "analiza", "analizy", "analiz"), plural(n_an, "analysis", "analyses", "analyses"))} '
             f'{L("narzędzi dodatkowych", "from the extra tools")}']
    if (data or {}).get("data_version"):
        lines.append(f'{L("Dane referencyjne", "Reference data")}: {data["data_version"]}')
    if linked:
        # analyses linked to the project but stored outside it (the standalone tools
        # have their own named sets) — the report lists them without pulling in their
        # content
        from gyracore_primer.assays import results as R
        tname = (lambda t: R.TOOLS.get(t, (t, t))[1 if i18n.LANG == "en" else 0])
        what = ", ".join(f'{esc(it.get("name", ""))}'
                         f' ({esc(tname(it.get("tool", "")))}, {it.get("n", 0)})'
                         for it in linked[:8])
        if len(linked) > 8:
            what += f" +{len(linked) - 8}"
        lines.append(f'{L("Powiązane analizy poza projektem", "Linked analyses outside the project")}: {what}')
    return (_cover_html(title, icon, lines)
            + f'<div class="app"><aside class="side"><nav class="tree">{"".join(tree)}</nav>'
            f'</aside><div class="mainv">{vhtml}</div></div>')


def project_data(outdir: str) -> dict:
    """The reference data stored in the project (the organism and the release),
    if any."""
    try:
        from gyracore_primer.data import projects
    except ImportError:
        return {}
    root = os.path.normpath(outdir or "")
    try:
        if projects.is_mode_dir(os.path.basename(root)):
            root = os.path.dirname(root)
        return projects.data_of(root)
    except OSError:
        return {}


def _pane_html(lang: str, keep: str, body: str, mark: str, gen: str) -> str:
    """One language version of the report: the content and the footer with the
    disclaimer.

    Both versions are in the file at once (the PL/EN switch is inside the report
    itself), so a file sent to someone reads in both languages without being
    generated again.
    """
    return (f'<div class="pane{"" if lang == keep else " hide"}" data-lang="{lang}">'
            + body
            + f'<div class="foot"><img src="{mark}" alt="">{APP_NAME} '
            f'{APP_VERSION} · {L("wygenerowano", "generated")} {esc(gen)}'
            f' · {L("wyniki in silico wymagają walidacji laboratoryjnej (MIQE)", "in silico results require laboratory validation (MIQE)")}'
            f'<br>{L("Twórca programu nie ponosi odpowiedzialności za wyniki eksperymentów.", "The author of the program accepts no liability for experimental results.")}'
            "</div></div>")


def _html_shell(head: str, icon: str, panes, tops, titles: dict, keep: str,
                head_html: str = "") -> str:
    """The shared shell of a report: the top bar, the language switch, the print
    buttons.

    The PDF is made from this same file (printed on white paper), so a project
    report and a tool-set report look and print the same way.
    """
    btn_all = _bi("Drukuj całość", "Print all", keep)
    btn_one = _bi("Drukuj tę stronę", "Print this page", keep)
    sw = ('<div class="langsw">'
          + "".join(f'<button data-setlang="{x}"{" class=on" if x == keep else ""}>'
                    f"{x.upper()}</button>" for x in ("pl", "en"))
          + "</div>")
    tjson = json.dumps(titles, ensure_ascii=False)
    return f"""<!DOCTYPE html>
<html lang="{keep}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(titles[keep])}</title><link rel="icon" href="{icon}">
<style>{CSS}{APP_CSS}{PRINT_CSS}</style>
<script>{JS.replace("%COPIED%", L("skopiowano ✓", "copied ✓"))}</script></head>
<body>
<div class="top"><div class="in"><img src="{icon}" alt="">
<div class="brand">{head_html or esc(head)}<small>{APP_NAME} · {"".join(tops)}</small></div>
<div class="sp"></div>{sw}
<button data-print="one" data-t-pl="Tylko otwarta strona jako PDF"
 data-t-en="Only the open page as PDF">{btn_one}</button>
<button data-print="all" data-t-pl="Cały raport jako PDF (wydruk na białej kartce)"
 data-t-en="The whole report as PDF (printed on white paper)">{btn_all}</button></div></div>
{"".join(panes)}
<script>var RT={tjson};{APP_JS}</script></body></html>"""


def interactive_html(modes: Dict[str, List[dict]], title: str = "", subtitle: str = "",
                     dirs: Optional[Dict[str, str]] = None,
                     analyses: Optional[Dict[str, List[dict]]] = None,
                     data: Optional[dict] = None,
                     linked: Optional[List[dict]] = None) -> str:
    """One HTML file for a project: the tree (primer design with its strategies,
    and the analyses of every tool below it), both language versions with a
    switch and printing on white paper (the PDF is made from this file). No
    external libraries — it can be e-mailed."""
    order = [m for m in ("main", "pan") if modes.get(m)] or [m for m in modes if modes[m]]
    icon = _b64(asset("primer_design_icon_128.png"))
    mark = _b64(asset("primer_design_icon_32.png"))
    gen = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    head = title or APP_NAME
    keep = i18n.LANG
    panes, tops, titles = [], [], {}
    try:
        for lang in ("pl", "en"):
            i18n.LANG = lang
            titles[lang] = f"{head} — {L('raport', 'report')} — {APP_NAME}"
            panes.append(_pane_html(lang, keep,
                                    _project_pane(modes, order, analyses, dirs, head,
                                                  icon, gen, data, linked),
                                    mark, gen))
            tops.append(f'<span class="tl{"" if lang == keep else " hide"}" data-lang="{lang}">'
                        f'{esc(subtitle) if subtitle else L("RT-qPCR · projektowanie starterów", "RT-qPCR · primer design")}'
                        "</span>")
    finally:
        i18n.LANG = keep
    return _html_shell(head, icon, panes, tops, titles, keep)


def run_html(tool: str, name: str, envs: List[dict],
             project: Optional[dict] = None, data: Optional[dict] = None) -> str:
    """The report of one standalone tool set — a single HTML file.

    A set does not belong to a project, so it has its own report: the tree of
    its analyses on the left, the content on the right, both language versions
    with a switch and printing on white paper (the PDF is made from this file,
    as in a project report). When the set is linked to a project, the report
    notes that — but the analyses stay where they are.
    """
    from gyracore_primer.assays import results as R
    icon = _b64(asset("primer_design_icon_128.png"))
    mark = _b64(asset("primer_design_icon_32.png"))
    gen = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    head = name or L("zestaw", "set")
    keep = i18n.LANG
    panes, tops, titles = [], [], {}
    n = len(envs)
    try:
        for lang in ("pl", "en"):
            i18n.LANG = lang
            tname = R.TOOLS.get(tool, (tool, tool))[1 if lang == "en" else 0]
            titles[lang] = f"{head} — {L('raport', 'report')} — {APP_NAME}"
            branches, views = _tool_branches({tool: envs})
            lines = [f'{L("Raport zestawu", "Set report")} · {gen}',
                     f'{tname} · {n} '
                     + L(plural(n, "analiza", "analizy", "analiz"),
                         plural(n, "analysis", "analyses", "analyses"))]
            if (project or {}).get("name"):
                lines.append(f'{L("Projekt", "Project")}: {project["name"]}'
                             + (f' ({project["created"]})' if project.get("created") else ""))
            dv = (data or {}).get("data_version") or (data or {}).get("organism")
            if dv:
                lines.append(f'{L("Dane referencyjne", "Reference data")}: {dv}')
            vhtml = "".join(
                f'<div class="view{"" if i == 0 else " hide"}" data-view="{esc(v)}">{h}</div>'
                for i, (v, h) in enumerate(views))
            body = (_cover_html(head, icon, lines)
                    + f'<div class="app"><aside class="side"><nav class="tree">'
                    f'{"".join(branches)}</nav></aside><div class="mainv">{vhtml}</div></div>')
            panes.append(_pane_html(lang, keep, body, mark, gen))
            tops.append(f'<span class="tl{"" if lang == keep else " hide"}" '
                        f'data-lang="{lang}">{esc(tname)}</span>')
    finally:
        i18n.LANG = keep
    return _html_shell(head, icon, panes, tops, titles, keep)


def run_report(folder: str, tool: str, name: str, project: Optional[dict] = None,
               data: Optional[dict] = None) -> str:
    """Writes the set report next to its analyses and returns the file path."""
    from gyracore_primer.assays import results as R
    envs = []
    for item in R.listing(folder):
        try:
            envs.append(R.load(item["path"]))
        except (OSError, ValueError):
            continue
    if not envs:
        raise ValueError("ten zestaw nie ma jeszcze żadnej analizy")
    if not data:                       # when none was given — we take it from the first analysis
        data = next((e.get("data") for e in envs if e.get("data")), None)
    path = os.path.join(folder, "report.html")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(run_html(tool, name, envs, project, data))
    return path


# ══════════════════════════════════════════════════════════════════════════════
#  PACZKA DLA RECENZENTA: czym to policzono
# ══════════════════════════════════════════════════════════════════════════════
def _audit_label(env: dict, i: int) -> str:
    raw = env.get("label") or ""
    known = _VALUES.get(raw)
    lab = L(known[0], known[1]) if known else raw
    return lab or str(env.get("saved", ""))[:16] or f"#{i + 1}"


def _audit_params(tool: str, env: dict) -> str:
    """What exactly was computed: the input, the settings and the calls with those
    numbers."""
    from gyracore_primer import audit
    inp = env.get("input") or {}
    st = env.get("settings") or {}
    out = (f'<h2>{L("Wejście", "Input")}</h2>'
           + (obj_html(inp, 3) or '<p class="muted">—</p>'))
    if st:
        out += f'<h2>{L("Ustawienia", "Settings")}</h2>{obj_html(st, 3)}'
    dat = env.get("data") or {}
    if dat:
        out += f'<h2>{L("Dane referencyjne", "Reference data")}</h2>{obj_html(dat, 3)}'
    calls = audit.calls(tool, env)
    shell = audit.shell(tool, env)
    if calls or shell:
        out += (f'<h2>{L("Jak to powtórzyć", "How to repeat it")}</h2>'
                f'<div class="sub">'
                + L("Argumenty pochodzą z pliku tej analizy, więc wklejone w Pythonie "
                    "liczą dokładnie to samo.",
                    "The arguments come from this analysis' file, so pasted into Python "
                    "they compute exactly the same.")
                + "</div>")
        for c in calls + shell:
            out += (f'<h3>{esc(c["title"])}</h3>'
                    f'<pre class="code">{esc(c["code"])}</pre>'
                    + (f'<div class="sub">{esc(c["note"])}</div>' if c.get("note") else ""))
    chain = env.get("toolchain") or {}
    if chain:
        out += (f'<h2>{L("Czym policzono", "Computed with")}</h2><dl class="kv">'
                + "".join(f"<dt>{esc(k)}</dt><dd>{esc(str(v))}</dd>"
                          for k, v in chain.items() if v) + "</dl>")
    return out


def _audit_limits(tool: str, env: Optional[dict] = None) -> str:
    """The thresholds and criteria — read from the module constants when the pack
    is made."""
    from gyracore_primer import audit
    rows = audit.limits(tool, env)
    if not rows:
        return ""
    def _val(v: str) -> str:
        """A Polish word value has its counterpart — e.g. the "restrykcyjny"
        profile."""
        known = _VALUES.get(str(v))
        return esc(L(known[0], known[1]) if known else str(v))

    body = "".join(f'<tr><td class="mono">{esc(r["name"])}</td>'
                   f'<td class="mono">{_val(r["value"])}</td>'
                   f'<td>{esc(r["what"])}</td></tr>' for r in rows)
    return (f'<h2>{L("Progi i kryteria", "Thresholds and criteria")}</h2>'
            f'<div class="sub">'
            + L("Wartości odczytane ze stałych modułu w chwili tworzenia paczki — nie są "
                "tu przepisane ręcznie, więc zgadzają się z kodem.",
                "The values are read from the module's constants when the pack is made — "
                "they are not copied by hand here, so they agree with the code.")
            + f'</div><div class="tbl"><table><thead><tr>'
            f'<th>{L("Stała", "Constant")}</th><th>{L("Wartość", "Value")}</th>'
            f'<th>{L("Co to jest", "What it is")}</th></tr></thead>'
            f"<tbody>{body}</tbody></table></div>")


def _audit_code(tool: str, env: Optional[dict]) -> str:
    """The excerpts of the code that computed the result — with the file and the
    line numbers."""
    from gyracore_primer import audit
    out = (f'<h2>{L("Kod, który to policzył", "The code that computed it")}</h2>'
           f'<div class="sub">'
           + L("Fragmenty czytane z działającego programu (moduł inspect), więc pokazują "
               "dokładnie ten kod, który dał ten wynik. Licencja GPL-3.0-or-later — kod "
               "wolno kopiować, zmieniać i publikować na tych samych warunkach.",
               "The excerpts are read from the running program (the inspect module), so "
               "they show exactly the code that produced this result. Licence "
               "GPL-3.0-or-later — the code may be copied, changed and published under "
               "the same terms.")
           + "</div>")
    last = ""
    for ex in audit.excerpts(tool, env):
        if ex["file"] != last:
            out += f'<h3>{esc(ex["file"])}</h3>'
            last = ex["file"]
        out += (f'<div class="srcf"><b>{esc(ex["name"])}</b> · {esc(ex["file"])}:'
                f'{ex["line"]}–{ex["line"] + ex["lines"] - 1}</div>'
                f'<pre class="code">{esc(ex["code"])}</pre>')
    return out


def _audit_methods(tool: str, env: Optional[dict]) -> str:
    """The methodology: the description from the module (formulas, criteria) and
    the full citations."""
    from gyracore_primer import audit
    out = (f'<h2>{L("Na jakiej podstawie to napisano", "What this is based on")}</h2>'
           f'<div class="sub">'
           + L("Opis metody leży w tym samym pliku co kod (docstring modułu), więc nie "
               "rozjeżdża się z rachunkiem. Program cytuje źródła — treści publikacji nie "
               "wolno tu przepisać, bo należy do wydawcy.",
               "The description of the method sits in the same file as the code (the "
               "module docstring), so it cannot drift from the computation. The program "
               "cites its sources — the text of a publication cannot be reproduced here, "
               "it belongs to its publisher.")
           + "</div>")
    for d in audit.docs(tool, env):
        out += (f'<div class="srcf">{esc(d["file"])}</div>'
                f'<pre class="code doc">{esc(d["text"])}</pre>')
    if tool == "design":
        try:
            from gyracore_primer import methods as M
            rows = "".join(
                f'<tr><td>{esc(pl if i18n.LANG != "en" else en)}</td>'
                f'<td>{_ref_links_html(dpl if i18n.LANG != "en" else den)}</td></tr>'
                for pl, en, dpl, den, _r in M.STEPS)
            out += (f'<h3>{L("Kroki metody", "Steps of the method")}</h3>'
                    f'<div class="tbl"><table><thead><tr>'
                    f'<th>{L("Krok", "Step")}</th><th>{L("Co robi program", "What the program does")}'
                    f"</th></tr></thead><tbody>{rows}</tbody></table></div>")
        except ImportError:
            pass
    refs = audit.refs(tool, env)
    if refs:
        out += (f'<h2>{L("Źródła", "References")}</h2>'
                f'<ol class="refs" style="list-style:none;padding-left:0">'
                f'{_refs_list_html(refs)}</ol>')
    return out


def audit_html(tool: str, name: str, envs: List[dict],
               project: Optional[dict] = None, data: Optional[dict] = None) -> str:
    """The reviewer pack — one HTML file; the PDF is made from it by printing.

    A reviewer sometimes asks about the arithmetic itself: with which code,
    which call, which thresholds and on what basis. The pack answers that from
    the program itself: it reads the code excerpts from the live functions, the
    thresholds from the constants, and assembles the calls from the parameters
    stored in the analyses — so it cannot be forgotten at a change in the code.
    """
    from gyracore_primer import audit
    from gyracore_primer.assays import results as R
    icon = _b64(asset("primer_design_icon_128.png"))
    mark = _b64(asset("primer_design_icon_32.png"))
    gen = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    head = name or L("zestaw", "set")
    keep = i18n.LANG
    libs = audit.libs()
    panes, tops, titles = [], [], {}
    n = len(envs)
    try:
        for lang in ("pl", "en"):
            i18n.LANG = lang
            tname = (L("Projektowanie starterów", "Primer design") if tool == "design"
                     else R.TOOLS.get(tool, (tool, tool))[1 if lang == "en" else 0])
            titles[lang] = (f"{head} — " + L("paczka dla recenzenta", "reviewer pack")
                            + f" — {APP_NAME}")
            tree, views = [], []
            leaves = []
            for i, env in enumerate(envs):
                lab = _audit_label(env, i)
                leaves.append(f'<button class="nav" data-view="a/{i}">{esc(lab)}'
                              f'<span class="gm">{esc(str(env.get("saved", ""))[:10])}'
                              "</span></button>")
                views.append((f"a/{i}", f"<h1>{esc(tname)} — {esc(lab)}</h1>"
                              f'<div class="sub">'
                              + L("Co policzono i czym — parametry tej analizy",
                                  "What was computed and with what — this analysis' "
                                  "parameters")
                              + f"</div>{_audit_params(tool, env)}"))
            if leaves:
                tree.append('<details open class="top1"><summary>'
                            + L("Co policzono", "What was computed")
                            + f'<span class="n">{n}</span></summary>'
                            f'<div class="leaves">{"".join(leaves)}</div></details>')
            first = envs[0] if envs else None
            extra = [("lim", L("Progi i kryteria", "Thresholds and criteria"),
                      _audit_limits(tool, first)),
                     ("code", L("Kod", "Code"), _audit_code(tool, first)),
                     ("met", L("Metodyka i źródła", "Method and references"),
                      _audit_methods(tool, first))]
            for key, label, body in extra:
                if not body:
                    continue
                tree.append(_nav_leaf(key, esc(label)))
                views.append((key, f"<h1>{esc(label)}</h1>"
                              f'<div class="sub">{esc(tname)}</div>{body}'))
            lines = [L("Paczka dla recenzenta", "Reviewer pack") + f" · {gen}",
                     f"{tname} · {n} "
                     + L(plural(n, "analiza", "analizy", "analiz"),
                         plural(n, "analysis", "analyses", "analyses"))]
            if (project or {}).get("name"):
                lines.append(f'{L("Projekt", "Project")}: {project["name"]}')
            dv = (data or {}).get("data_version") or (data or {}).get("organism")
            if dv:
                lines.append(f'{L("Dane referencyjne", "Reference data")}: {dv}')
            lines.append(" · ".join(f"{k} {v}" for k, v in libs.items()
                                    if v and k != "program"))
            vhtml = "".join(
                f'<div class="view{"" if i == 0 else " hide"}" data-view="{esc(v)}">{h}</div>'
                for i, (v, h) in enumerate(views))
            body = (_cover_html(head, icon, lines)
                    + f'<div class="app"><aside class="side"><nav class="tree">'
                    f'{"".join(tree)}</nav></aside><div class="mainv">{vhtml}</div></div>')
            panes.append(_pane_html(lang, keep, body, mark, gen))
            tops.append(f'<span class="tl{"" if lang == keep else " hide"}" '
                        f'data-lang="{lang}">{esc(tname)} · '
                        + esc(L("paczka dla recenzenta", "reviewer pack")) + "</span>")
    finally:
        i18n.LANG = keep
    return _html_shell(head, icon, panes, tops, titles, keep)


# ══════════════════════════════════════════════════════════════════════════════
#  THE DOCUMENTATION: the whole program step by step, without running anything
# ══════════════════════════════════════════════════════════════════════════════
#: a documentation chapter: (key, PL title, EN title, the tool in
#: audit.SPEC, the method steps by their titles from methods.STEPS, PL intro,
#: EN intro).
#: We point at the steps by title, not by number, because the numbers change
#: whenever a step is added. A test makes sure that every method step belongs to
#: exactly one chapter — a new step with no chapter breaks the tests.
#: The intro is written in both languages rather than taken from the module
#: docstring: once the docstrings were Polish, they would have been a foreign
#: body in the English version.
HANDBOOK = (
    ("design", "Projektowanie starterów RT-qPCR", "RT-qPCR primer design", "design",
     ("Sekwencje i warianty genu", "Wybór transkryptu", "Region docelowy",
      "Kandydaci (Primer3)", "Ochrona przed gDNA", "Struktury w warunkach reakcji",
      "Dostępność matrycy", "Specyficzność wobec wariantów", "Off-target i pseudogeny",
      "Geny bez intronów (bakterie, archeony, wirusy)", "Kontrola gospodarza",
      "SNP w miejscach wiązania", "Struktura amplikonu", "Krzywa topnienia (model)",
      "Sonda hydrolizująca (opcjonalnie)", "Detekcja produktu", "Ranking i rekomendacja",
      "Region docelowy i rodzaj materiału", "Sprawdzanie własnych starterów",
      "Gotowe pary z baz", "Własne sekwencje (FASTA)", "Cel DNA (region genomu)"),
     "Główne narzędzie: pary starterów (i opcjonalnie sonda) dla podanych genów, "
     "w jednej z dwóch strategii — pan-izoformowej (jedna para wykrywa wszystkie "
     "kodujące warianty genu) albo wariantu głównego (tylko MANE Select, ze starterem "
     "na złączu ekson–ekson). Kandydatów daje Primer3; program przepuszcza je przez "
     "kolejne kontrole: struktury w warunkach reakcji, specyficzność wobec wariantów, "
     "off-target i gDNA przez BLAST, SNP w miejscach wiązania i krzywą topnienia "
     "produktu. Tym samym zestawem kontroli sprawdza pary wpisane przez użytkownika.",
     "The main tool: primer pairs (and optionally a probe) for the genes you give, in "
     "one of two strategies — pan-isoform (one pair detects every coding variant of the "
     "gene) or main variant (MANE Select only, with a primer spanning an exon–exon "
     "junction). Primer3 provides the candidates; the program then runs them through "
     "the checks: structures in reaction conditions, specificity across variants, "
     "off-target and gDNA by BLAST, SNPs in the binding sites and the melt curve of the "
     "product. The same set of checks is used on pairs you enter yourself."),
    ("oligo", "Analizator oligonukleotydów", "Oligonucleotide analyzer", "oligo",
     ("Analizator oligonukleotydów",),
     "Osobna strona do sprawdzenia dowolnego oligonukleotydu (8–60 nt), bez "
     "projektowania: Tm w warunkach reakcji i w warunkach domyślnych Primer3, GC, "
     "spinka, homodimer, a po podaniu drugiego oligo także heterodimer i dimer "
     "zakotwiczony na końcu 3′.",
     "A separate page for checking any oligonucleotide (8–60 nt), without designing "
     "anything: Tm in reaction conditions and in the Primer3 default conditions, GC, "
     "hairpin, homodimer and — when you give a second oligo — the heterodimer and the "
     "3′-anchored dimer."),
    ("cloning", "Klonowanie i sekwencjonowanie Sangera", "Cloning and Sanger sequencing",
     "cloning",
     ("Startery do klonowania (ORF)", "Sekwencjonowanie Sangera (sprawdzenie konstruktu)"),
     "Startery amplifikujące otwartą ramkę odczytu (ORF) z ogonem 5′: miejscem "
     "restrykcyjnym z zasadami ochronnymi albo własną nakładką na wektor (Gibson, "
     "In-Fusion). Położenie ORF bierze się z adnotacji CDS, a nie ze zgadywania ramki. "
     "Druga część strony układa plan sekwencjonowania Sangera: ile reakcji i jakimi "
     "starterami odczytać cały insert.",
     "Primers that amplify an open reading frame (ORF) with a 5′ tail: a restriction "
     "site with protective bases, or your own overlap with the vector (Gibson, "
     "In-Fusion). The ORF position comes from the CDS annotation, not from guessing the "
     "frame. The second part of the page plans Sanger sequencing: how many reactions "
     "and which primers are needed to read the whole insert."),
    ("snp", "Genotypowanie SNP", "SNP genotyping", "snp", ("Genotypowanie SNP",),
     "Trzy rodzaje oznaczenia dla jednego wariantu: ARMS (osobny starter na każdy "
     "allel, dwie reakcje), tetra-ARMS (jedna reakcja, prążki rozdzielane na żelu) "
     "i HRM (krótki amplikon, genotyp z krzywej topnienia). Starter allelospecyficzny "
     "dostaje celowe drugie niedopasowanie blisko końca 3′, bo samo niedopasowanie "
     "terminalne nie zawsze blokuje wydłużanie.",
     "Three assay types for one variant: ARMS (a separate primer for each allele, two "
     "reactions), tetra-ARMS (one reaction, bands resolved on a gel) and HRM (a short "
     "amplicon, the genotype read from the melt curve). The allele-specific primer is "
     "given a deliberate second mismatch near its 3′ end, because a terminal mismatch "
     "alone does not always block extension."),
    ("methyl", "Metylacja (DNA po konwersji)", "Methylation (converted DNA)", "methyl",
     ("Metylacja (DNA po konwersji wodorosiarczynem)",),
     "Program sam liczy konwersję wodorosiarczynem podanego odcinka i szuka wysp CpG, "
     "a potem projektuje oznaczenia: BSP (startery bez CpG, z kontrolą pełnej "
     "konwersji), MSP (osobna para dla matrycy zmetylowanej i niezmetylowanej) oraz "
     "MS-HRM (krótki amplikon i przewidywana różnica Tm obu produktów).",
     "The program computes the bisulfite conversion of the sequence you give and looks "
     "for CpG islands, then designs the assays: BSP (CpG-free primers with a control of "
     "complete conversion), MSP (a separate pair for the methylated and the unmethylated "
     "template) and MS-HRM (a short amplicon and the predicted Tm difference between the "
     "two products)."),
    ("dpcr", "Cyfrowy PCR (dPCR)", "Digital PCR (dPCR)", "dpcr", ("Cyfrowy PCR (dPCR)",),
     "Stężenie liczone z rozkładu Poissona na podstawie liczby partycji dodatnich, "
     "razem z przedziałem ufności i podpowiedzią rozcieńczenia, które daje najmniejszy "
     "błąd. Program dobiera też enzym do trawienia DNA genomowego — taki, który nie "
     "tnie wewnątrz amplikonu.",
     "The concentration is computed from Poisson statistics using the number of positive "
     "partitions, with a confidence interval and a suggested dilution that gives the "
     "smallest error. The program also helps pick an enzyme for digesting genomic DNA — "
     "one that does not cut inside the amplicon."),
    ("project", "Projekt, dane i raportowanie", "Project, data and reporting", None,
     ("Zgodność starterów w projekcie", "Wersje danych i metryczka", "Tabela MIQE",
      "Geny referencyjne", "Walidacja w laboratorium"),
     "To, co spina resztę: projekt jest właścicielem analiz i pamięta, na jakim wydaniu "
     "danych referencyjnych je policzono (metryczka z sumami kontrolnymi). Tu też: "
     "zgodność starterów różnych genów w multipleksie, tabela MIQE do publikacji, "
     "kandydaci na geny referencyjne i arkusz walidacji z krzywą standardową.",
     "What holds the rest together: a project owns the analyses and remembers which "
     "release of the reference data they were computed on (a data record with "
     "checksums). Also here: compatibility of primers from different genes in a "
     "multiplex, the MIQE table for publication, candidate reference genes and a "
     "validation worksheet with a standard curve."),
)


def _steps_by_title():
    """{the PL title of a step: the row from methods.STEPS} — one place to look a
    step up."""
    from gyracore_primer import methods as M
    return {row[0]: row for row in M.STEPS}


def _handbook_steps(titles) -> str:
    """The method steps of a chapter: what the program does and on what basis."""
    index = _steps_by_title()
    rows = ""
    for t in titles:
        row = index.get(t)
        if not row:
            continue
        pl, en, dpl, den, refs = row
        rows += (f'<tr><td><b>{esc(pl if i18n.LANG != "en" else en)}</b></td>'
                 f'<td>{_ref_links_html(dpl if i18n.LANG != "en" else den)}'
                 + (f'<div class="gm">{_ref_links_html(refs)}</div>' if refs else "")
                 + "</td></tr>")
    if not rows:
        return ""
    return (f'<h2>{L("Jak to jest liczone, krok po kroku", "How it is computed, step by step")}'
            f'</h2><div class="sub">'
            + L("Opis pochodzi z tej samej listy, którą program pokazuje na stronie "
                "„O programie” — nie jest przepisany osobno. W nawiasach kwadratowych "
                "numery źródeł; ich pełne opisy są w rozdziale „Wszystkie źródła”.",
                "The description comes from the same list the program shows on the "
                "“About” page — it is not written out separately. Numbers in square "
                "brackets are sources; their full entries are in the “All sources” "
                "chapter.")
            + f'</div><div class="tbl"><table><thead><tr>'
            f'<th style="width:22%">{L("Krok", "Step")}</th>'
            f'<th>{L("Co robi program", "What the program does")}</th>'
            f"</tr></thead><tbody>{rows}</tbody></table></div>")


def _handbook_intro(pl: str, en: str) -> str:
    """The chapter intro in the reader's language.

    We do not take the module docstring here, even though it sits in the same
    file as the code: a docstring exists in one language only, while this
    document is read in two.
    """
    return (f'<h2>{L("Czym jest to narzędzie", "What this tool is")}</h2>'
            f'<p class="lead">{esc(L(pl, en))}</p>')


def _handbook_code(tool: str) -> str:
    """The chapter's code — the source itself in the Polish version, a list of
    places in the code in the English one.

    The code is written in English (the names, the comments, the docstrings),
    but the messages the program produces are kept in its base language, Polish:
    they are the keys of the translation table (``i18n``) and the values stored
    in the result files (e.g. ``"not_checked:sieć"``), so they cannot be
    translated without changing what the program stores. Printing the source in
    the English version would therefore put Polish sentences into an English
    document. Instead it gives what is language-neutral and just as useful: the
    function name, the file and the line numbers — anyone can find the same
    place in the sources with them.
    """
    from gyracore_primer import audit
    rows = audit.excerpts(tool, None)
    if not rows:
        return ""
    if i18n.LANG != "en":
        return _audit_code(tool, None)
    body = "".join(f'<tr><td class="mono">{esc(r["name"])}</td>'
                   f'<td class="mono">{esc(r["file"])}</td>'
                   f'<td class="mono">{r["line"]}–{r["line"] + r["lines"] - 1}</td></tr>'
                   for r in rows)
    return (f'<h2>The code that computes it</h2>'
            f'<div class="sub">The code is written in English, but the messages the '
            f'program produces stay in its base language, Polish — they are the keys of '
            f'the translation table — so the source is not reproduced in the English '
            f'version. These are the functions that do the work, with the file and line '
            f'numbers: the same places in the repository, under GPL-3.0-or-later. Switch '
            f'to PL above to read the code here.</div>'
            f'<div class="tbl"><table><thead><tr><th>Function</th><th>File</th>'
            f'<th>Lines</th></tr></thead><tbody>{body}</tbody></table></div>')


def _handbook_limits_chapter() -> str:
    """The chapter "What the program does not do" — the LIMITS list from the
    "About" page."""
    from gyracore_primer import methods as M
    items = "".join(f"<li>{_ref_links_html(pl if i18n.LANG != 'en' else en)}</li>"
                    for pl, en in M.LIMITS)
    return (f'<div class="note warn">{esc(L(M.STATUS[0], M.STATUS[1]))}</div>'
            f'<div class="sub">'
            + L("To samo zastrzeżenie, które program pokazuje na stronie „O programie”. "
                "Wynik in silico jest propozycją — walidacja w laboratorium jest "
                "obowiązkowa.",
                "The same caveats the program shows on the “About” page. An in-silico "
                "result is a proposal — laboratory validation is mandatory.")
            + f'</div><ul>{items}</ul>')


def handbook_html() -> str:
    """The program documentation — one HTML file; the PDF is made from it by
    printing.

    A description of the whole program tool by tool, and inside every tool step
    by step: what is computed, with which thresholds, with which code and on
    what basis. Written for anyone who wants to check it — a reviewer, a
    colleague, a student, someone simply curious how it computes.

    It differs from the reviewer pack (`audit_html`) in that it needs NO
    computed analysis: that one describes one particular result, this one
    describes the program.

    Everything is assembled from the program itself: the steps from
    `methods.STEPS`, the thresholds from the module constants, the code
    excerpts from the live functions (`inspect`), the sources from the citation
    list. That is why the description cannot drift from the code after a change
    in the program.
    """
    from gyracore_primer import audit
    icon = _b64(asset("primer_design_icon_128.png"))
    mark = _b64(asset("primer_design_icon_32.png"))
    gen = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    keep = i18n.LANG
    libs = audit.libs()
    panes, tops, titles = [], [], {}
    try:
        for lang in ("pl", "en"):
            i18n.LANG = lang
            head = L("Dokumentacja", "Documentation")
            titles[lang] = f"{head} — {APP_NAME} {APP_VERSION}"
            tree, views = [], []
            leaves = []
            for key, t_pl, t_en, tool, steps, i_pl, i_en in HANDBOOK:
                label = t_pl if lang != "en" else t_en
                leaves.append(_nav_leaf(f"h/{key}", esc(label)))
                body = (_handbook_intro(i_pl, i_en) + _handbook_steps(steps)
                        + (_audit_limits(tool) if tool else "")
                        + (_handbook_code(tool) if tool else ""))
                views.append((f"h/{key}", f"<h1>{esc(label)}</h1>"
                              f'<div class="sub">'
                              + L("Kroki, progi i kod tego narzędzia",
                                  "Steps, thresholds and code of this tool")
                              + f"</div>{body}"))
            tree.append('<details open class="top1"><summary>'
                        + L("Narzędzia", "Tools")
                        + f'<span class="n">{len(leaves)}</span></summary>'
                        f'<div class="leaves">{"".join(leaves)}</div></details>')
            extra = [("lim", L("Czego program nie robi", "What the program does not do"),
                      _handbook_limits_chapter()),
                     ("src", L("Wszystkie źródła", "All sources"),
                      f'<ol class="refs" style="list-style:none;padding-left:0">'
                      f"{_refs_list_html(audit.refs('design', None))}</ol>")]
            for key, label, b in extra:
                tree.append(_nav_leaf(key, esc(label)))
                views.append((key, f"<h1>{esc(label)}</h1>{b}"))
            from gyracore_primer import methods as M
            lines = [head + f" · {gen}",
                     L("Co program liczy, jak i na jakiej podstawie — narzędzie po "
                       "narzędziu, krok po kroku",
                       "What the program computes, how and on what basis — tool by tool, "
                       "step by step"),
                     L("Do czytania bez uruchamiania czegokolwiek; nie trzeba mieć "
                       "pobranych danych",
                       "Readable without running anything; no downloaded data needed"),
                     L(M.STATUS[0], M.STATUS[1]),
                     " · ".join(f"{k} {v}" for k, v in libs.items() if v)]
            vhtml = "".join(
                f'<div class="view{"" if i == 0 else " hide"}" data-view="{esc(v)}">{h}</div>'
                for i, (v, h) in enumerate(views))
            body = (_cover_html(head, icon, lines)
                    + f'<div class="app"><aside class="side"><nav class="tree">'
                    f'{"".join(tree)}</nav></aside><div class="mainv">{vhtml}</div></div>')
            panes.append(_pane_html(lang, keep, body, mark, gen))
            tops.append(f'<span class="tl{"" if lang == keep else " hide"}" '
                        f'data-lang="{lang}">'
                        + esc(L("co program liczy i na jakiej podstawie",
                                "what the program computes and on what basis"))
                        + "</span>")
    finally:
        i18n.LANG = keep
    # The title in the bar switches together with the content (the "tl" class),
    # because once EN is chosen nothing in the document may stay Polish. The shell
    # adds the program name itself, so here we give only the document title.
    head_html = "".join(
        f'<span class="tl{"" if lang == keep else " hide"}" data-lang="{lang}">'
        + esc("Dokumentacja" if lang == "pl" else "Documentation") + "</span>"
        for lang in ("pl", "en"))
    return _html_shell(L("Dokumentacja", "Documentation"), icon, panes, tops,
                       titles, keep, head_html=head_html)


#: the file name of the documentation in the user's data folder
HANDBOOK_FILE = "documentation.html"


def write_handbook(folder: str) -> str:
    """Writes the documentation into the given folder and returns the path."""
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, HANDBOOK_FILE)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(handbook_html())
    return path

def audit_report(folder: str, tool: str, name: str, project: Optional[dict] = None,
                 data: Optional[dict] = None) -> str:
    """Writes the reviewer pack next to the analyses it describes."""
    from gyracore_primer import audit
    from gyracore_primer.assays import results as R
    envs = []
    for item in R.listing(folder):
        try:
            envs.append(R.load(item["path"]))
        except (OSError, ValueError):
            continue
    if not envs:
        raise ValueError("ten zestaw nie ma jeszcze żadnej analizy")
    if not data:
        data = next((e.get("data") for e in envs if e.get("data")), None)
    path = os.path.join(folder, audit.FILE)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(audit_html(tool, name, envs, project, data))
    return path


def design_audit_html(outdir: str, title: str = "") -> str:
    """The reviewer pack for primer design inside a project.

    The design results live in the primers.json of every gene, not in tool
    envelopes, so we assemble the parameters from those files — one "analysis"
    per project strategy (main variant, pan-isoform).
    """
    from gyracore_primer import audit
    modes = project_modes(outdir)
    envs = [audit.design_env(items) for _m, items in modes.items() if items]
    if not envs:
        raise ValueError("w tym projekcie nie ma jeszcze wyników projektowania")
    return audit_html("design", title or project_title(outdir), envs,
                      data=project_data(outdir))


def project_modes(outdir: str) -> Dict[str, List[dict]]:
    """The results of all the strategies of the project that the folder outdir
    belongs to (a strategy folder or a project folder). For an ordinary folder —
    one strategy."""
    try:
        from gyracore_primer.data import projects
    except ImportError:
        projects = None
    root = os.path.normpath(outdir)
    if projects and projects.is_mode_dir(os.path.basename(root)):
        root = os.path.dirname(root)
    dirs = projects.mode_dirs(root) if projects else {}
    out = {}
    for m, d in (dirs or {}).items():
        items = collect(d) if os.path.isdir(d) else []
        if items:
            out[m] = items
    if not out:
        items = collect(outdir)
        if items:
            out[items[0].get("mode", "main")] = items
    return out


def project_dirs(outdir: str) -> Dict[str, str]:
    """{strategy: folder} of the project that outdir belongs to."""
    try:
        from gyracore_primer.data import projects
        root = os.path.normpath(outdir)
        if projects.is_mode_dir(os.path.basename(root)):
            root = os.path.dirname(root)
        return dict(projects.mode_dirs(root)) or {}
    except Exception:                                        # noqa: BLE001
        return {}


def project_analyses(outdir: str) -> Dict[str, List[dict]]:
    """The stored analyses of the extra tools of the project the folder belongs to
    (a strategy folder or a project folder). Unreadable files are skipped — the
    report has to be produced even when one analysis is damaged."""
    try:
        from gyracore_primer.data import projects
        from gyracore_primer.assays import results as R
    except ImportError:
        return {}
    root = os.path.normpath(outdir)
    if projects.is_mode_dir(os.path.basename(root)):
        root = os.path.dirname(root)
    out: Dict[str, List[dict]] = {}
    for tool, entries in (projects.analyses(root) or {}).items():
        envs = []
        for e in entries:
            try:
                envs.append(R.load(e["path"], tool))
            except (OSError, ValueError, KeyError):
                continue
        if envs:
            out[tool] = envs
    return out


def project_title(outdir: str) -> str:
    try:
        from gyracore_primer.data import projects
        root = os.path.normpath(outdir)
        if projects.is_mode_dir(os.path.basename(root)):
            root = os.path.dirname(root)
        meta = projects.load(root) or {}
        return meta.get("name") or os.path.basename(root)
    except Exception:                                        # noqa: BLE001
        return os.path.basename(os.path.normpath(outdir))


# ══════════════════════════════════════════════════════════════════════════════
#  WRITING THE REPORTS TO DISK
# ══════════════════════════════════════════════════════════════════════════════
def write_gene_reports(json_path: str, html_path: Optional[str] = None,
                       link_index: bool = True) -> dict:
    """A gene report on disk. The PDF is made from this file — with the "Print"
    button inside the report itself — so that it always matches what is on
    screen (the range and the language) and the program needs no PDF
    library."""
    with open(json_path, encoding="utf-8") as fh:
        d = json.load(fh)
    html_path = html_path or os.path.join(os.path.dirname(json_path), "report.html")
    with open(html_path, "w", encoding="utf-8") as fh:
        fh.write(gene_html(d, link_index=link_index))
    for old in ("report.pdf", "raport.pdf"):        # PDFs from earlier versions
        try:
            os.remove(os.path.join(os.path.dirname(json_path), old))
        except OSError:
            pass
    return {"html": html_path}


def collect(outdir: str) -> List[dict]:
    items, order = [], []
    summ = os.path.join(outdir, "summary.tsv")
    if os.path.isfile(summ):
        with open(summ, encoding="utf-8") as fh:
            head = fh.readline().rstrip("\n").split("\t")
            for line in fh:
                row = dict(zip(head, line.rstrip("\n").split("\t")))
                if row.get("symbol"):
                    order.append(row["symbol"])
    subs = order + sorted(x for x in os.listdir(outdir)
                          if x not in order and os.path.isdir(os.path.join(outdir, x)))
    seen = set()
    for sub in subs:
        jp = os.path.join(outdir, sub, "primers.json")
        if sub in seen or not os.path.isfile(jp):
            continue
        seen.add(sub)
        with open(jp, encoding="utf-8") as fh:
            items.append(json.load(fh))
    return items


# ══════════════════════════════════════════════════════════════════════════════
#  THE MIQE TABLE (the assay information for a publication)
# ══════════════════════════════════════════════════════════════════════════════
def miqe_rows(items: List[dict]) -> List[List[str]]:
    """The best pair of every gene in the layout of the assay information MIQE /
    MIQE 2.0 require: the gene symbol and ID, the accession, the location, the
    length and sequence of the amplicon, the primer (and probe) sequences, the
    Tm, the in-silico specificity check, the SNPs."""
    head = [L("Gen", "Gene"), "Gene ID", L("Organizm", "Organism"),
            L("Akcesja RefSeq", "RefSeq accession"), L("Strategia", "Strategy"),
            "Forward 5′→3′", "Reverse 5′→3′", L("Sonda 5′→3′", "Probe 5′→3′"),
            L("Lokalizacja (egzony; pozycje)", "Location (exons; positions)"),
            L("Amplikon [bp]", "Amplicon [bp]"),
            L("Tm F/R [°C] (Primer3)", "Tm F/R [°C] (Primer3)"),
            L("Tm F/R w reakcji [°C]", "Tm F/R in reaction [°C]"),
            L("Tm produktu [°C]", "Product Tm [°C]"),
            L("Ochrona gDNA", "gDNA protection"),
            L("Specyficzność wobec wariantów", "Specificity across variants"),
            L("Off-target (BLAST RNA)", "Off-target (BLAST RNA)"),
            L("gDNA / pseudogeny (BLAST)", "gDNA / pseudogenes (BLAST)"),
            "SNP (dbSNP)", L("Rekomendowana", "Recommended"),
            L("Sekwencja amplikonu", "Amplicon sequence")]
    rows = [head]
    for d0 in items:
        d = _loc(d0)
        p = (d.get("pairs") or [None])[0]
        if not p:
            continue
        rows.append([
            d.get("symbol", ""), str(d.get("gene_id", "")), d.get("organism", ""),
            d.get("main_accession", ""),
            d.get("mode_label", ""), p["left_seq"], p["right_seq"], p.get("probe_seq", ""),
            f"F {p.get('left_exons', '')}, R {p.get('right_exons', '')}; "
            f"{p['left_start'] + 1}–{p['right_start'] + 1}",
            str(p["product_size"]), f"{p['left_tm']} / {p['right_tm']}",
            f"{p.get('left_tm_lab')} / {p.get('right_tm_lab')}", str(p.get("product_tm", "")),
            p.get("gdna_text", ""), p.get("spec_text", ""),
            st_label(p.get("offtarget_status", "")), st_label(p.get("gdna_status", "")),
            st_label(p.get("snp_status") or "not_run"),
            L("tak", "yes") if p.get("recommended") else L("nie", "no"),
            p.get("amplicon_seq", "")])
    return rows


def write_miqe(outdir: str, items: List[dict]) -> dict:
    rows = miqe_rows(items)
    out = {}
    tsv = os.path.join(outdir, "miqe_primers.tsv")
    with open(tsv, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write("\t".join(str(x).replace("\t", " ") for x in r) + "\n")
    out["tsv"] = tsv
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Font, PatternFill
        wb = Workbook()
        ws = wb.active
        ws.title = "MIQE"
        for r in rows:
            ws.append(r)
        for c in ws[1]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="3D1F7A")
            c.alignment = Alignment(wrap_text=True, vertical="center")
        widths = [10, 10, 14, 14, 26, 26, 26, 28, 28, 10, 14, 14, 10, 30, 30, 18, 18, 18, 12, 60]
        for i, w in enumerate(widths, start=1):
            ws.column_dimensions[chr(64 + i) if i <= 26 else "A"].width = w
        ws.freeze_panes = "B2"
        xp = os.path.join(outdir, "miqe_primers.xlsx")
        wb.save(xp)
        out["xlsx"] = xp
    except ImportError:
        pass
    return out


def _miqe_html(items: List[dict], links: bool) -> str:
    rows = miqe_rows(items)
    if len(rows) < 2:
        return ""
    keep = [0, 3, 5, 6, 7, 8, 9, 13, 15, 17]          # the most important columns in the preview
    th = "".join(f"<th>{esc(rows[0][k])}</th>" for k in keep)
    body = "".join("<tr>" + "".join(
        f"<td class='{'seq' if k in (5, 6, 7) else ''}'>{esc(r[k])}</td>" for k in keep) + "</tr>"
        for r in rows[1:])
    dl = (' · <a href="miqe_primers.xlsx">Excel</a> · <a href="miqe_primers.tsv">TSV</a>'
          if links else "")
    return (f'<h2>{L("Tabela MIQE — najlepsza para każdego genu", "MIQE table — best pair of each gene")}</h2>'
            f'<div class="sub">{L("Informacje o teście wymagane do publikacji (MIQE / MIQE 2.0). Pełna tabela z sekwencjami amplikonów", "Assay information required for publication (MIQE / MIQE 2.0). Full table with amplicon sequences")}{dl}</div>'
            f'<div class="tbl"><table><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div>')


def _warn(msg: str) -> None:
    """A warning from the report — where something missing changes the content of
    the result.

    The report gets no progress callback, so we use the engine's log: in the
    program window it lands in the "Log" panel, and from the command line on the
    output. A silent failure is unacceptable here, because the user would
    describe something in their methods that the report does not hold.
    """
    try:
        from gyracore_primer.engine.design import log
        log(msg, "WARN")
    except Exception:                                        # noqa: BLE001
        print(f"[WARN] {msg}", flush=True)


def write_index(outdir: str, run_info: Optional[dict] = None,
                html_path: Optional[str] = None) -> dict:
    items = collect(outdir)
    run = dict(run_info or {})
    try:
        from gyracore_primer.data import provenance
        run.setdefault("sources", provenance.load_project(outdir))
    except Exception as e:                                   # noqa: BLE001
        _warn(f"nie wczytałam metryczki danych ({e}) — raport nie poda wydania "
              f"ani sum kontrolnych")
    if items:
        run.setdefault("mode", items[0].get("mode"))
        run.setdefault("mode_label", items[0].get("mode_label"))
        run.setdefault("organism", items[0].get("organism"))
        run.setdefault("profile", items[0].get("profile"))
    html_path = html_path or os.path.join(outdir, "index.html")
    # files from earlier versions: names from before 1.18.0 and the PDFs which,
    # since 3.9.0,
    # are made from the HTML report rather than inside the program
    for old in ("raport_zbiorczy.pdf", "miqe_startery.tsv", "miqe_startery.xlsx",
                "summary_report.pdf"):
        try:
            os.remove(os.path.join(outdir, old))
        except OSError:
            pass
    try:
        write_miqe(outdir, items)
    except OSError:
        pass
    # the interactive report: all the project's strategies in one file
    modes = project_modes(outdir) or ({run.get("mode", "main"): items} if items else {})
    dirs = project_dirs(outdir) or {run.get("mode", "main"): outdir}
    try:
        from gyracore_primer.engine import compat
        compat.save(outdir, compat.compute(items))
    except Exception as e:                                   # noqa: BLE001
        _warn(f"nie policzyłam zgodności par w multipleksie ({e}) — tej sekcji "
              f"nie będzie w raporcie")
    page = interactive_html(modes, project_title(outdir), dirs=dirs,
                            analyses=project_analyses(outdir),
                            data=project_data(outdir))
    with open(html_path, "w", encoding="utf-8") as fh:
        fh.write(page)
    out = {"html": html_path}
    try:
        from gyracore_primer.data import projects
        root = os.path.normpath(outdir)
        if projects.is_mode_dir(os.path.basename(root)):
            proj = os.path.join(os.path.dirname(root), "project_report.html")
            with open(proj, "w", encoding="utf-8") as fh:
                fh.write(page)
            try:
                os.remove(os.path.join(os.path.dirname(root), "raport_projektu.html"))
            except OSError:
                pass
            out["project_html"] = proj
    except (ImportError, OSError):
        pass
    return out

