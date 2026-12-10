# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""
gyracore_primer/audit.py — the reviewer pack: what computed this.

A reviewer sometimes asks not about the result but about the arithmetic: by
which formula, with which code, with which parameters and on what basis. This
module collects that from the program itself rather than from a separate
description that could drift from the code:

  * the excerpts of the code that computed the result — read with ``inspect``
    from the live functions, together with the file and the line numbers
    (nothing here is copied by hand, so it cannot be forgotten at an update),
  * the thresholds and criteria — read from the module constants at the moment
    the pack is made,
  * the calls with the parameters of **this** analysis — rebuilt from the result
    envelope (``.gcres.json``), ready to paste into Python,
  * the methodology and the full citations — from the module docstring and from
    the list of sources.

What is not here and cannot be: excerpts of other people's publications. The
program cites the source (authors, journal, year, DOI) and shows what follows
from it in the code — the text of an article is the publisher's copyright.

The module imports neither the program window nor primer3 — so that the pack can
be made even when the computation runs elsewhere.
"""

import importlib
import inspect
import os
import textwrap
from typing import Dict, List, Optional, Tuple

from gyracore_primer.i18n import L

#: the tools that have a reviewer pack (the keys as in results.TOOLS,
#: "design" is primer design inside a project)
TOOLS = ("design", "oligo", "cloning", "snp", "methyl", "dpcr")

#: the file name of the pack in the set / project folder
FILE = "reviewer_pack.html"


# ══════════════════════════════════════════════════════════════════════════════
#  CO CZYTAMY Z KODU
# ══════════════════════════════════════════════════════════════════════════════
#: tool -> (module, the functions that always compute, {part of the analysis: functions})
#: a "part of the analysis" is a selected assay (kinds) or a kind of calculation (dPCR):
#: the pack shows the code of what was really computed, not of the whole module.
SPEC: Dict[str, dict] = {
    "oligo": {
        "mod": "gyracore_primer.assays.oligo",
        "core": ("clean", "check", "analyze", "_struct"),
        "also": (("gyracore_primer.engine.design",
                  ("three_prime_complement_run", "max_repeat_units")),),
        "limits": ("MIN_LEN", "MAX_LEN", "P3_DEFAULT"),
    },
    "methyl": {
        "mod": "gyracore_primer.assays.methyl",
        "core": ("clean", "convert", "cpg_positions", "_window_ok", "cpg_islands",
                 "_kw", "_tm", "_struct", "_end_stab", "_gc", "_runs", "_ok",
                 "design", "run"),
        "parts": {
            "bsp": ("_conv_c_count", "_pick_bsp", "_bsp_cands", "_pair_bsp", "design_bsp"),
            "msp": ("_msp_cands", "design_msp"),
            "mshrm": ("design_mshrm",),
        },
        "limits": ("CGI_WIN", "CGI_GC", "CGI_OE", "BSP_LEN", "BSP_TM", "MSP_LEN",
                   "MSP_TM", "TM_OPT", "GC_RANGE", "STRUCT_MAX", "BSP_AMP", "MSP_AMP",
                   "HRM_AMP", "MIN_CONV_C", "MIN_CPG_AMP"),
    },
    "snp": {
        "mod": "gyracore_primer.assays.snp",
        "core": ("clean", "parse_marked", "snp_class", "_kw", "_tm", "_struct",
                 "end_stability", "_gc", "_runs", "_ok_primer", "_pick_common",
                 "_pick_common_bounded", "design", "run"),
        "parts": {
            "arms": ("_allele_primer", "_allele_primer_relaxed", "design_arms"),
            "tetra": ("design_tetra",),
            "hrm": ("design_hrm",),
        },
        "online": ("fetch_variant", "sequence_around", "for_variant"),
        "limits": ("AS_LEN", "AS_WIDE", "COM_LEN", "TM_TARGET", "TM_RANGE", "TM_WIDE",
                   "TM_WIDER", "GC_RANGE", "GC_WIDE", "MM_POS", "HRM_AMP", "ARMS_AMP",
                   "STRUCT_MAX", "END_MIN"),
    },
    "cloning": {
        "mod": "gyracore_primer.assays.cloning",
        "core": ("clean", "orf_from_cds", "longest_orf", "_tm", "_anneal", "_struct",
                 "_guard", "build_primer", "design"),
        "parts": {
            "enzymes": ("enzyme", "enzyme_info", "enzyme_sites"),
            "sanger": (),
        },
        "also_part": {"sanger": (("gyracore_primer.assays.sanger",
                                  ("occurrences", "_candidate", "_pick", "plan")),)},
        "limits": ("STOPS", "STRUCT_WARN", "TM_DIFF", "TAIL_MAX", "ANNEAL", "ANNEAL_TM",
                   "GUARD_N", "GUARDS"),
    },
    "dpcr": {
        "mod": "gyracore_primer.assays.dpcr",
        "core": (),
        "parts": {
            "conc": ("_wilson", "cv_of", "concentration"),
            "plan": ("cv_of", "plan"),
            "digest": ("digest_options",),
        },
        "limits": ("Z95", "LAMBDA_OPT", "LAMBDA_GOOD", "DEFAULT_PARTITION_NL",
                   "DEFAULT_PARTITIONS", "DIGEST_CANDIDATES"),
    },
    "design": {
        "mod": "gyracore_primer.engine.design",
        "core": ("_global_args", "_probe_args", "design_on_junctions", "design_pairs",
                 "find_unique_junctions", "choose_main_transcript",
                 "three_prime_complement_run", "max_repeat_units", "evaluate_structures",
                 "template_accessibility", "primer_binds", "products_from_sites",
                 "classify_variant_specificity", "classify_pan_isoform",
                 "run_blast_sites", "_parse_blast_line", "offtarget_check"),
        "also": (("gyracore_primer.engine.assay",
                  ("amplicon_structure", "melt_profile", "snp_check_pairs")),
                 ("gyracore_primer.engine.melt", ("na_equivalent", "melt", "find_peaks"))),
        "limits": (),
    },
}

#: the description of a threshold: constant -> (PL, EN). What is not here we show
#: without a description — the name and the value are information too.
WHAT: Dict[str, Tuple[str, str]] = {
    "MIN_LEN": ("najkrótsza przyjmowana sekwencja [nt]", "shortest accepted sequence [nt]"),
    "MAX_LEN": ("najdłuższa przyjmowana sekwencja [nt]", "longest accepted sequence [nt]"),
    "P3_DEFAULT": ("warunki domyślne Primer3 (do Tm „jak w Primer3”)",
                   "Primer3 default conditions (for the “as in Primer3” Tm)"),
    "CGI_WIN": ("okno przy szukaniu wysp CpG [nt]", "window for CpG island search [nt]"),
    "CGI_GC": ("wyspa CpG: najmniejsze G+C [%]", "CpG island: minimum G+C [%]"),
    "CGI_OE": ("wyspa CpG: obserwowane/oczekiwane CpG",
               "CpG island: observed/expected CpG"),
    "BSP_LEN": ("starter BSP: długość [nt]", "BSP primer: length [nt]"),
    "BSP_TM": ("starter BSP: Tm [°C]", "BSP primer: Tm [°C]"),
    "MSP_LEN": ("starter MSP: długość [nt]", "MSP primer: length [nt]"),
    "MSP_TM": ("starter MSP: Tm [°C]", "MSP primer: Tm [°C]"),
    "TM_OPT": ("Tm, do której program celuje [°C]", "Tm the program aims at [°C]"),
    "GC_RANGE": ("GC startera [%]", "primer GC [%]"),
    "STRUCT_MAX": ("spinka / homodimer: najwyższa Tm [°C]",
                   "hairpin / homodimer: highest Tm [°C]"),
    "BSP_AMP": ("amplikon BSP [bp]", "BSP amplicon [bp]"),
    "MSP_AMP": ("amplikon MSP [bp]", "MSP amplicon [bp]"),
    "HRM_AMP": ("amplikon HRM [bp]", "HRM amplicon [bp]"),
    "MIN_CONV_C": ("starter BSP: ile C musi być zamienionych",
                   "BSP primer: how many C must be converted"),
    "MIN_CPG_AMP": ("ile CpG powinien obejmować amplikon",
                    "how many CpG the amplicon should cover"),
    "AS_LEN": ("starter allelospecyficzny: długość [nt]",
               "allele-specific primer: length [nt]"),
    "AS_WIDE": ("starter allelospecyficzny: długość w kroku awaryjnym [nt]",
                "allele-specific primer: length in the fallback step [nt]"),
    "COM_LEN": ("starter wspólny / zewnętrzny: długość [nt]",
                "common / outer primer: length [nt]"),
    "TM_TARGET": ("Tm, do której program celuje [°C]", "Tm the program aims at [°C]"),
    "TM_RANGE": ("Tm startera wspólnego [°C]", "common primer Tm [°C]"),
    "TM_WIDE": ("Tm startera allelospecyficznego [°C]", "allele-specific primer Tm [°C]"),
    "TM_WIDER": ("Tm w kroku awaryjnym [°C]", "Tm in the fallback step [°C]"),
    "GC_WIDE": ("GC w kroku awaryjnym [%] (zakres domyślny Primer3)",
                "GC in the fallback step [%] (Primer3 default range)"),
    "MM_POS": ("celowe niedopasowanie: pozycja od końca 3′",
               "deliberate mismatch: position from the 3′ end"),
    "ARMS_AMP": ("produkt allelospecyficzny [bp]", "allele-specific product [bp]"),
    "END_MIN": ("najniższa trwałość końca 3′ na własnym allelu [°C]",
                "lowest 3′-end stability on its own allele [°C]"),
    "STOPS": ("kodony stop", "stop codons"),
    "STRUCT_WARN": ("spinka / dimer całego startera: ostrzeżenie od [°C]",
                    "hairpin / dimer of the whole primer: warning from [°C]"),
    "TM_DIFF": ("dopuszczalna różnica Tm części wiążących [°C]",
                "allowed Tm difference of the annealing parts [°C]"),
    "TAIL_MAX": ("najdłuższy ogon użytkownika [nt]", "longest user tail [nt]"),
    "ANNEAL": ("część wiążąca: długość [nt]", "annealing part: length [nt]"),
    "ANNEAL_TM": ("część wiążąca: najniższa Tm [°C]", "annealing part: lowest Tm [°C]"),
    "GUARD_N": ("zasady ochronne przed miejscem restrykcyjnym",
                "protective bases before the restriction site"),
    "GUARDS": ("gotowe odcinki ochronne", "ready-made protective stretches"),
    "Z95": ("kwantyl 0,975 rozkładu normalnego (przedział 95 %)",
            "0.975 quantile of the normal distribution (95 % interval)"),
    "LAMBDA_OPT": ("λ o najmniejszym CV", "λ with the smallest CV"),
    "LAMBDA_GOOD": ("zakres roboczy λ", "working λ range"),
    "DEFAULT_PARTITION_NL": ("objętość partycji [nL] — z instrukcji aparatu",
                             "partition volume [nL] — from the instrument manual"),
    "DEFAULT_PARTITIONS": ("liczba partycji (domyślna)", "number of partitions (default)"),
    "DIGEST_CANDIDATES": ("enzymy rozważane do trawienia",
                          "enzymes considered for digestion"),
}


# ══════════════════════════════════════════════════════════════════════════════
#  KOD
# ══════════════════════════════════════════════════════════════════════════════
def _root() -> str:
    from gyracore_primer.paths import ROOT
    return str(ROOT)


def rel(path: str) -> str:
    """The file path as in the repository — without the directories of the
    author's computer."""
    try:
        return os.path.relpath(os.path.abspath(path), _root()).replace(os.sep, "/")
    except ValueError:                        # inny dysk (Windows)
        return os.path.basename(path)


def excerpt(obj) -> Optional[dict]:
    """An excerpt of a live function's code: {"file", "line", "lines", "name",
    "code"}.

    We read from the code that is running right now, so the pack cannot show
    anything other than what computed the result.
    """
    try:
        src, line = inspect.getsourcelines(obj)
        path = inspect.getsourcefile(obj) or ""
    except (OSError, TypeError):
        return None
    code = textwrap.dedent("".join(src)).rstrip()
    return {"file": rel(path), "line": line, "lines": len(src),
            "name": getattr(obj, "__qualname__", getattr(obj, "__name__", "?")),
            "code": code}


def module_doc(modname: str) -> Optional[dict]:
    """The description of the method from the top of the module — this is the "on
    what basis it was written".

    The module docstring carries the formulas and the source numbers, and it
    sits in the same file as the code, so one cannot drift from the other.
    """
    try:
        mod = importlib.import_module(modname)
    except ImportError:
        return None
    doc = (mod.__doc__ or "").strip()
    if not doc:
        return None
    return {"file": rel(getattr(mod, "__file__", "") or modname), "text": doc}


def _names(tool: str, env: Optional[dict]) -> List[Tuple[str, Tuple[str, ...]]]:
    """(module, functions) for this analysis — only what was really computed."""
    spec = SPEC.get(tool) or {}
    mod = spec.get("mod", "")
    out: List[Tuple[str, Tuple[str, ...]]] = [(mod, tuple(spec.get("core") or ()))]
    for part in parts_used(tool, env):
        names = (spec.get("parts") or {}).get(part) or ()
        if names:
            out.append((mod, tuple(names)))
        for m, ns in (spec.get("also_part") or {}).get(part, ()):
            out.append((m, tuple(ns)))
    if tool == "snp" and ((env or {}).get("input") or {}).get("rs"):
        out.append((mod, tuple(spec.get("online") or ())))
    for m, ns in spec.get("also") or ():
        out.append((m, tuple(ns)))
    return out


def parts_used(tool: str, env: Optional[dict]) -> List[str]:
    """Which parts of the tool computed this result (the assays, the kind of
    calculation).

    Without an envelope — all of them: a pack for the whole tool makes sense
    too.
    """
    spec = SPEC.get(tool) or {}
    have = list((spec.get("parts") or {}).keys())
    if env is None:
        return have
    st = env.get("settings") or {}
    inp = env.get("input") or {}
    if tool == "dpcr":
        kind = {"conc": "conc", "plan": "plan", "digest": "digest"}.get(
            inp.get("kind") or "conc", "conc")
        return [kind]
    out = [k for k in (st.get("kinds") or []) if k in have]
    if tool == "cloning":
        out = []
        if (st.get("enz_f") or "").strip() or (st.get("enz_r") or "").strip():
            out.append("enzymes")
        if st.get("sanger"):
            out.append("sanger")
    return out or [k for k in have if k not in ("enzymes", "sanger")]


def excerpts(tool: str, env: Optional[dict] = None) -> List[dict]:
    """The excerpts of the code that computed this analysis — in file order."""
    out, seen = [], set()
    for modname, names in _names(tool, env):
        if not modname or not names:
            continue
        try:
            mod = importlib.import_module(modname)
        except ImportError:
            continue
        for n in names:
            obj = getattr(mod, n, None)
            key = f"{modname}.{n}"
            if obj is None or key in seen:
                continue
            seen.add(key)
            ex = excerpt(obj)
            if ex:
                out.append(ex)
    out.sort(key=lambda e: (e["file"], e["line"]))
    return out


def docs(tool: str, env: Optional[dict] = None) -> List[dict]:
    """The method descriptions of the modules used in this analysis (no
    repeats)."""
    out, seen = [], set()
    for modname, names in _names(tool, env):
        if not modname or modname in seen or not names:
            continue
        seen.add(modname)
        d = module_doc(modname)
        if d:
            out.append(d)
    return out


#: primer design: the thresholds are not module constants but fields of the
#: argument set (the profile + the project settings) — we read them from there
DESIGN_LIMITS = (
    "profile", "detection", "material", "tm_min", "tm_opt", "tm_max", "tm_diff",
    "gc_clamp", "max_end_gc", "max_poly_x", "max_dinuc_repeats", "max_3prime_pairs",
    "count_wobble", "allow_relax_3p", "max_hairpin_tm", "max_dimer_tm",
    "max_end_dimer_tm", "eval_at_lab", "amplicon_min", "amplicon_max",
    "eej_min_3p", "eej_max_3p", "eej_min_5p", "unique_flank", "common_kmer",
    "spec_total_mm", "spec_3p_mm", "spec_3p_window", "max_site_pair_prob",
    "max_target_size", "num_return", "blast_word_size", "blast_evalue",
    "blast_max_targets", "blast_top", "snp_maf", "ignore_predicted",
)

DESIGN_WHAT: Dict[str, Tuple[str, str]] = {
    "profile": ("profil oceny (progi struktur)", "evaluation profile (structure thresholds)"),
    "detection": ("odczyt: qpcr / gel / dpcr", "readout: qpcr / gel / dpcr"),
    "material": ("materiał: standard / ffpe / oligo(dT)",
                 "material: standard / ffpe / oligo(dT)"),
    "tm_min": ("Tm startera: najniższa [°C]", "primer Tm: lowest [°C]"),
    "tm_opt": ("Tm, do której celuje Primer3 [°C]", "Tm that Primer3 aims at [°C]"),
    "tm_max": ("Tm startera: najwyższa [°C]", "primer Tm: highest [°C]"),
    "tm_diff": ("dopuszczalna różnica Tm w parze [°C]",
                "allowed Tm difference within a pair [°C]"),
    "gc_clamp": ("ile G/C musi być na końcu 3′", "how many G/C must be at the 3′ end"),
    "max_end_gc": ("najwięcej G/C w 5 ostatnich nt", "most G/C in the last 5 nt"),
    "max_poly_x": ("najdłuższy ciąg tej samej zasady", "longest run of the same base"),
    "max_dinuc_repeats": ("najwięcej powtórzeń dinukleotydu",
                          "most dinucleotide repeats"),
    "max_3prime_pairs": ("najdłuższe parowanie końców 3′ [nt]",
                         "longest 3′-end pairing [nt]"),
    "count_wobble": ("czy liczyć pary G·T", "whether G·T pairs count"),
    "allow_relax_3p": ("czy wolno poluzować regułę końca 3′",
                       "whether the 3′-end rule may be relaxed"),
    "max_hairpin_tm": ("spinka: najwyższa Tm [°C]", "hairpin: highest Tm [°C]"),
    "max_dimer_tm": ("dimer: najwyższa Tm [°C]", "dimer: highest Tm [°C]"),
    "max_end_dimer_tm": ("dimer końca 3′: najwyższa Tm [°C]",
                         "3′-end dimer: highest Tm [°C]"),
    "eval_at_lab": ("struktury liczone w warunkach reakcji (nie domyślnych Primer3)",
                    "structures computed at the reaction conditions (not Primer3 defaults)"),
    "amplicon_min": ("amplikon: najkrótszy [bp]", "amplicon: shortest [bp]"),
    "amplicon_max": ("amplikon: najdłuższy [bp]", "amplicon: longest [bp]"),
    "eej_min_3p": ("ile nt startera musi leżeć za złączem (koniec 3′)",
                   "how many nt of the primer must lie past the junction (3′ end)"),
    "eej_max_3p": ("najwięcej nt za złączem (koniec 3′)",
                   "most nt past the junction (3′ end)"),
    "eej_min_5p": ("ile nt startera musi leżeć przed złączem",
                   "how many nt of the primer must lie before the junction"),
    "unique_flank": ("ile nt wokół złącza musi być niepowtarzalne",
                     "how many nt around the junction must be unique"),
    "common_kmer": ("długość wspólnego odcinka przy strategii pan-izoformowej [nt]",
                    "length of the common stretch in the pan-isoform strategy [nt]"),
    "spec_total_mm": ("ile niedopasowań jeszcze pozwala starterowi przyłączyć się",
                      "how many mismatches still let a primer bind"),
    "spec_3p_mm": ("ile niedopasowań przy końcu 3′ blokuje przyłączenie",
                   "how many mismatches near the 3′ end block binding"),
    "spec_3p_window": ("okno przy końcu 3′ [nt]", "window at the 3′ end [nt]"),
    "max_site_pair_prob": ("dostępność matrycy: najwyższe prawdopodobieństwo sparowania",
                           "template accessibility: highest pairing probability"),
    "max_target_size": ("najdłuższy produkt uboczny uznany za realny [bp]",
                        "longest side product treated as real [bp]"),
    "num_return": ("ile par Primer3 ma zwrócić", "how many pairs Primer3 returns"),
    "blast_word_size": ("BLAST: długość słowa", "BLAST: word size"),
    "blast_evalue": ("BLAST: e-value", "BLAST: e-value"),
    "blast_max_targets": ("BLAST: ile trafień", "BLAST: how many hits"),
    "blast_top": ("ile par idzie do kontroli BLAST", "how many pairs go to the BLAST check"),
    "snp_maf": ("SNP: najniższa częstość allelu, którą zgłaszamy",
                "SNP: lowest allele frequency reported"),
    "ignore_predicted": ("czy pomijać transkrypty przewidywane (XM_/XR_)",
                         "whether predicted transcripts (XM_/XR_) are skipped"),
}


def design_env(items: List[dict]) -> dict:
    """A stand-in envelope for primer design.

    Design does not write a `.gcres.json` — its result is the primers.json of
    every gene. The pack needs one place with the parameters, so it assembles
    them from those files (the genes, the organism, the profile, the reaction
    conditions, the library versions).
    """
    first = next((d for d in items if d), {}) or {}
    genes = [d.get("symbol") or "" for d in items if d.get("symbol")]
    lab = dict(first.get("lab") or {})
    return {
        "tool": "design",
        "label": first.get("mode_label") or first.get("mode") or "",
        "saved": first.get("generated") or "",
        "program": f"GyraCore Primer Design {first.get('program_version', '')}".strip(),
        "toolchain": dict(first.get("toolchain") or {}),
        "input": {"genes": genes, "organism": first.get("organism") or "",
                  "strategy": first.get("mode_label") or first.get("mode") or ""},
        "settings": {"profile": first.get("profile") or "",
                     "mode": first.get("mode") or "", "lab": lab,
                     "source": first.get("source") or ""},
        "data": {"organism": first.get("organism") or "",
                 "data_version": first.get("data_version") or ""},
        "result": {},
        "references": [tuple(x) for x in (first.get("references") or [])],
    }


def _design_limits(env: Optional[dict]) -> List[dict]:
    """The primer design thresholds from the profile stored in the result."""
    prof = ((env or {}).get("settings") or {}).get("profile") or "restrykcyjny"
    try:
        from gyracore_primer.engine import design as eng
        a = eng.default_args(profile=prof)
        eng.apply_profile(a)
    except Exception:                                        # noqa: BLE001
        return []
    out = []
    for name in DESIGN_LIMITS:
        if not hasattr(a, name):
            continue
        pl, en = DESIGN_WHAT.get(name, ("", ""))
        out.append({"name": name, "value": _show(getattr(a, name)),
                    "what": L(pl, en) if pl else ""})
    return out


def limits(tool: str, env: Optional[dict] = None) -> List[dict]:
    """The thresholds and criteria — read from the module constants now, not
    copied."""
    if tool == "design":
        return _design_limits(env)
    spec = SPEC.get(tool) or {}
    try:
        mod = importlib.import_module(spec.get("mod", ""))
    except ImportError:
        return []
    out = []
    for name in spec.get("limits") or ():
        if not hasattr(mod, name):
            continue
        val = getattr(mod, name)
        pl, en = WHAT.get(name, ("", ""))
        out.append({"name": name, "value": _show(val),
                    "what": L(pl, en) if pl else ""})
    return out


def _show(v) -> str:
    """The value of a constant as it stands in the code (without Python's
    quotes)."""
    if isinstance(v, tuple) and len(v) == 2 and all(isinstance(x, (int, float)) for x in v):
        return f"{_num(v[0])} – {_num(v[1])}"
    if isinstance(v, (tuple, list)):
        return ", ".join(str(x) for x in v)
    if isinstance(v, dict):
        return ", ".join(f"{k} = {_num(x)}" for k, x in v.items())
    return _num(v)


def _num(v) -> str:
    if isinstance(v, float):
        s = f"{v:.6f}".rstrip("0").rstrip(".")
        return s or "0"
    return str(v)


# ══════════════════════════════════════════════════════════════════════════════
#  THE CALLS WITH THE PARAMETERS OF THIS ANALYSIS
# ══════════════════════════════════════════════════════════════════════════════
#: up to this many nt the call carries the whole sequence; a longer one would
#: not survive the clipboard in any sensible form — then a pointer to the
#: analysis file is left instead
SEQ_MAX = 20000


def seq_literal(s: str, per: int = 60) -> str:
    """A sequence as Python notation made of lines of `per` characters.

    The call has to be pasteable and compute **the same thing**, so the
    sequence goes into the pack whole — a shortened one would compute something
    else.
    """
    s = s or ""
    if len(s) <= per:
        return repr(s)
    if len(s) > SEQ_MAX:
        return (repr(s[:per]) + f"  # … {len(s)} nt — całość w pliku analizy "
                f"(.gcres.json, pole input)")
    rows = [s[i:i + per] for i in range(0, len(s), per)]
    body = "\n".join(f'    "{r}"' for r in rows)
    return f"(          # {len(s)} nt\n{body}\n)"


def _py(v, cut: int = 0) -> str:
    """A value in Python notation; `cut` switches on the line-by-line sequence
    notation."""
    if isinstance(v, str) and cut:
        return seq_literal(v, cut)
    if isinstance(v, dict):
        return "{" + ", ".join(f"{k!r}: {_py(x)}" for k, x in v.items()) + "}"
    if isinstance(v, (list, tuple)):
        inner = ", ".join(_py(x) for x in v)
        return f"[{inner}]" if isinstance(v, list) else f"({inner}{',' if len(v) == 1 else ''})"
    return repr(v)


def _lab(st: dict) -> dict:
    return dict(st.get("lab") or {})


def _pair(v) -> tuple:
    """[min, max] from the envelope as numbers — in JSON they are sometimes text
    from a form."""
    try:
        return (int(str(v[0]).strip()), int(str(v[1]).strip()))
    except (TypeError, ValueError, IndexError):
        return ()


def calls(tool: str, env: dict) -> List[dict]:
    """The calls with which the program computed this analysis — with its
    parameters.

    This is not an example of "how it could be done": the arguments come from
    the result envelope, so pasted into Python they compute exactly the same.
    """
    inp = dict((env or {}).get("input") or {})
    st = dict((env or {}).get("settings") or {})
    dat = dict((env or {}).get("data") or {})
    out: List[dict] = []
    if tool == "oligo":
        out.append({
            "title": L("Analiza oligonukleotydów", "Oligonucleotide analysis"),
            "code": "from gyracore_primer.assays import oligo\n\n"
                    f"res = oligo.analyze(seqs={_py(inp.get('seqs') or [])},\n"
                    f"                    kinds={_py(inp.get('kinds') or [])},\n"
                    f"                    lab={_py(_lab(st))},\n"
                    f"                    profile={_py(st.get('profile') or 'restrykcyjny')})"})
    elif tool == "methyl":
        lim = st.get("limits") or {}
        opts = {"kinds": st.get("kinds") or [], "strand": st.get("strand") or "top",
                "bsp_amp": _pair(lim.get("bsp")), "msp_amp": _pair(lim.get("msp")),
                "hrm_amp": _pair(lim.get("mshrm"))}
        opts = {k: v for k, v in opts.items() if v not in ((), None)}
        out.append({
            "title": L("Startery do analizy metylacji", "Methylation analysis primers"),
            "code": "from gyracore_primer.assays import methyl\n\n"
                    f"seq = {_py(inp.get('text') or '', 60)}\n"
                    f"opts = {_py(opts)}\n"
                    f"res = methyl.run(seq, lab={_py(_lab(st))}, opts=opts)"})
    elif tool == "snp":
        lim = st.get("limits") or {}
        opts = {"kinds": st.get("kinds") or [], "mismatch": bool(st.get("mismatch")),
                "amp": _pair(lim.get("arms")), "hrm_amp": _pair(lim.get("hrm"))}
        opts = {k: v for k, v in opts.items() if v not in ((), None)}
        gdb = dat.get("genome_db") or ""
        out.append({
            "title": L("Startery do genotypowania", "Genotyping primers"),
            "code": "from gyracore_primer.assays import snp\n\n"
                    f"opts = {_py(opts)}\n"
                    f"seq = {_py(inp.get('text') or '', 60)}\n"
                    f"res = snp.run(rs={_py(inp.get('rs') or '')}, text=seq,\n"
                    f"              organism={_py(st.get('organism') or dat.get('organism') or '')},\n"
                    f"              genome_db={_py(gdb)},\n"
                    f"              lab={_py(_lab(st))}, opts=opts)"})
    elif tool == "cloning":
        san = st.get("sanger")
        if isinstance(san, bool):             # koperta z formularza: dwa osobne pola
            san = ({"read_usable": int(str(st.get("read_usable") or 0) or 0) or 700,
                    "both_strands": bool(st.get("both_strands"))} if san else None)
        opts = {"enz_f": st.get("enz_f") or "", "enz_r": st.get("enz_r") or "",
                "extra_f": st.get("extra_f") or "", "extra_r": st.get("extra_r") or "",
                "keep_stop": bool(st.get("keep_stop", True)),
                "keep_frame": bool(st.get("keep_frame")),
                "guard_n": int(str(st.get("guard_n") or 0) or 0), "sanger": san}
        q = (inp.get("query") or "").strip()
        if q:
            code = ("from gyracore_primer.assays import cloning\n\n"
                    f"opts = {_py(opts)}\n"
                    f"res = cloning.for_gene({_py(q)},\n"
                    f"                       local_db={_py(dat.get('local_index') or '')},\n"
                    f"                       lab={_py(_lab(st))}, **opts)")
        else:
            code = ("from gyracore_primer.assays import cloning\n\n"
                    f"opts = {_py(opts)}\n"
                    f"seq = {_py(inp.get('text') or '', 60)}\n"
                    f"res = cloning.for_sequence(seq, lab={_py(_lab(st))}, **opts)")
        out.append({"title": L("Startery do klonowania", "Cloning primers"), "code": code})
    elif tool == "dpcr":
        kind = inp.get("kind") or "conc"
        g = lambda k, d="": str(inp.get(k, "") or d).strip() or d   # noqa: E731
        p_nl = str(st.get("partition_nl") or "").strip()
        parts_ = str(st.get("partitions") or "").strip()
        if kind == "plan":
            out.append({
                "title": L("Plan rozcieńczenia", "Dilution plan"),
                "code": "from gyracore_primer.assays import dpcr\n\n"
                        f"res = dpcr.plan(copies_per_ul={g('expected', '0')},\n"
                        f"                partitions={parts_ or '20000'},\n"
                        f"                partition_nl={p_nl or '0.85'},\n"
                        f"                sample_ul={g('plan_sample', '1.0')})"})
        elif kind == "digest":
            out.append({
                "title": L("Dobór enzymu do trawienia", "Choice of digestion enzyme"),
                "code": "from gyracore_primer.assays import dpcr\n\n"
                        f"amplicon = {_py(inp.get('amplicon') or '', 60)}\n"
                        "res = dpcr.digest_options(amplicon)"})
        else:
            out.append({
                "title": L("Stężenie z partycji dodatnich",
                           "Concentration from positive partitions"),
                "code": "from gyracore_primer.assays import dpcr\n\n"
                        f"res = dpcr.concentration(positives={g('positives', '0')},\n"
                        f"                         partitions={parts_ or g('partitions', '0')},\n"
                        f"                         partition_nl={p_nl or '0.85'},\n"
                        f"                         dilution={g('dilution', '1.0')},\n"
                        f"                         sample_ul={g('sample_ul', 'None') or 'None'})"})
    elif tool == "design":
        lab = _lab(st)
        over = {"organism": inp.get("organism") or "", "profile": st.get("profile") or "",
                "mode": st.get("mode") or "", "lab_mv": lab.get("mv"),
                "lab_mg": lab.get("mg"), "lab_dntp": lab.get("dntp"),
                "lab_primer_nm": lab.get("primer_nm"), "lab_ta": lab.get("ta"),
                "data_version": dat.get("data_version") or ""}
        over = {k: v for k, v in over.items() if v not in ("", None)}
        out.append({
            "title": L("Projektowanie starterów", "Primer design"),
            "code": "from gyracore_primer.engine import design as eng\n\n"
                    f"genes = {_py(inp.get('genes') or [])}\n"
                    f"a = eng.default_args(**{_py(over)})\n"
                    "a.outdir = '<folder wyników>'\n"
                    "eng.run_batch([(g, None) for g in genes], a)",
            "note": L("Pozostałe pola zestawu argumentów (progi, parametry BLAST) mają "
                      "wartości domyślne profilu — wszystkie wypisuje sekcja „Progi "
                      "i kryteria”. Ścieżki do danych referencyjnych zależą od komputera, "
                      "więc nie ma ich w wywołaniu.",
                      "The remaining fields of the argument set (thresholds, BLAST "
                      "parameters) hold the profile's default values — they are all listed "
                      "in the “Thresholds and criteria” section. Paths to reference data "
                      "depend on the computer, so they are not part of the call.")})
    return out


def shell(tool: str, env: Optional[dict] = None) -> List[dict]:
    """The commands the program runs outside Python (BLAST+).

    The primers are checked by ``blastn`` — a reviewer has every right to know
    with which parameters, because they decide what counted as a match.
    """
    if tool != "design":
        return []
    return [{
        "title": L("Kontrola specyficzności (BLAST+)", "Specificity check (BLAST+)"),
        "code": "blastn -task blastn-short -db <baza> -query <startery.fa> \\\n"
                "       -outfmt '6 qseqid sseqid pident length mismatch gapopen "
                "qstart qend sstart send evalue bitscore qlen qseq sseq stitle' \\\n"
                "       -evalue 1000 -word_size 7 -dust no -soft_masking false \\\n"
                "       -max_target_seqs 5000 -num_threads <n>",
        "note": L("Parametry z funkcji run_blast_sites() poniżej; dopasowania ocenia "
                  "_parse_blast_line() (liczba niedopasowań i niedopasowania przy "
                  "końcu 3′), a nie samo e-value.",
                  "The parameters come from run_blast_sites() below; hits are judged by "
                  "_parse_blast_line() (number of mismatches and mismatches near the 3′ "
                  "end), not by e-value alone.")}]


# ══════════════════════════════════════════════════════════════════════════════
#  SOURCES
# ══════════════════════════════════════════════════════════════════════════════
def refs(tool: str, env: Optional[dict] = None) -> List[Tuple[str, str]]:
    """The full citations of the sources this calculation rests on.

    The numbers come from the envelope (stored while computing), from the module
    docstrings and from the module's list of sources; the descriptions come from
    gyracore_primer.methods, so that a citation is one and the same across the
    whole program.
    """
    from gyracore_primer import methods
    all_refs = dict(methods.REFERENCES)
    tags: List[str] = []
    for t, _r in ((env or {}).get("references") or []):
        if t not in tags:
            tags.append(t)
    for d in docs(tool, env):
        for t in methods.ref_tags(d["text"]):
            if t not in tags:
                tags.append(t)
    spec = SPEC.get(tool) or {}
    try:
        mod = importlib.import_module(spec.get("mod", ""))
        for t, _r in getattr(mod, "REFERENCES", ()):
            if t not in tags:
                tags.append(t)
    except ImportError:
        pass
    if tool == "design":
        tags = [t for t, _r in methods.REFERENCES]
    def key(t):
        return int("".join(c for c in t if c.isdigit()) or 0)
    return [(t, all_refs[t]) for t in sorted(set(tags), key=key) if t in all_refs]


def libs() -> dict:
    """The versions of the libraries that computed the result (the same function
    as in the envelopes)."""
    try:
        from gyracore_primer.engine.design import toolchain
        return toolchain()
    except Exception:                                        # noqa: BLE001
        from gyracore_primer.version import APP_NAME, VERSION
        return {"program": f"{APP_NAME} {VERSION}"}
