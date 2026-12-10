# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""
gyracore_primer/assays/results.py — saving and restoring the results of the
extra tools.

Primer design has projects (a folder with `primers.json` and the reports). The
extra tools — the oligo analyzer, cloning, Sanger, SNP genotyping, methylation,
dPCR — had nothing: the result lived on the screen and vanished with the window.

One file = one result. The envelope holds everything needed to reproduce it:
what was entered (`input`), the conditions it was computed in (`settings`), what
came out (`result`) and what computed it (`toolchain` — the versions of
primer3-py, ViennaRNA, BLAST+ and the rest).

Keeping the file is not yet reproducing. That is why `compare()` puts the stored
result against one computed now and says what differs — and when something does,
it also shows which tool versions changed. Without that, "reproducing" would
mean no more than that the file still opens.
"""

import datetime
import json
import os
import re
from typing import Any, List, Optional, Tuple

SCHEMA = 1
EXT = ".gcres.json"
DIR_NAME = "tools"

#: the tools that save results in this format (key -> name in the window)
TOOLS = {
    "oligo": ("Analizator oligo", "Oligonucleotide analyzer"),
    "cloning": ("Klonowanie", "Cloning"),
    "sanger": ("Sekwencjonowanie Sangera", "Sanger sequencing"),
    "snp": ("Genotypowanie SNP", "SNP genotyping"),
    "methyl": ("Metylacja", "Methylation"),
    "dpcr": ("dPCR", "dPCR"),
}

#: fields that change on every run and say nothing about a difference in the result
VOLATILE = {"generated", "saved", "checked", "recorded", "date", "time", "elapsed", "secs"}


# ══════════════════════════════════════════════════════════════════════════════
#  KOPERTA
# ══════════════════════════════════════════════════════════════════════════════
def envelope(tool: str, inp: dict, settings: dict, result: dict,
             refs: Optional[List[Tuple[str, str]]] = None, label: str = "",
             project: Optional[dict] = None, data: Optional[dict] = None) -> dict:
    """A result ready to be saved.

    tool     — a key from TOOLS,
    inp      — exactly what the user entered (to type into the form again),
    settings — reaction conditions, profile, thresholds,
    result   — the tool's result,
    refs     — the sources this tool rests on,
    label    — a short description for the file name (e.g. the gene symbol),
    project  — the project this analysis belongs to: {"name", "created"}. A
               reference only — the analysis is not stored inside the project,
               but it remembers what it was about, so a file sent to someone
               says the same as the program does.
    data     — the reference data it was computed on (organism, release, files);
               without that, a year later there is no telling what the result
               came from.
    """
    if tool not in TOOLS:
        raise ValueError(f"nieznane narzędzie: {tool}")
    from gyracore_primer.engine.design import toolchain
    from gyracore_primer.version import APP_NAME, VERSION
    return {
        "schema": SCHEMA,
        "tool": tool,
        "label": label,
        "program": f"{APP_NAME} {VERSION}",
        "program_version": VERSION,
        "saved": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "toolchain": toolchain(),
        "input": inp,
        "settings": settings,
        "result": result,
        "references": [[t, r] for t, r in (refs or [])],
        "project": dict(project) if project else None,
        "data": dict(data) if data else None,
    }


def save(env: dict, path: str) -> str:
    """Writes the envelope; returns the path. It writes through a temporary file,
    so an interruption halfway through leaves no damaged result."""
    folder = os.path.dirname(os.path.abspath(path))
    if folder:
        os.makedirs(folder, exist_ok=True)
    tmp = path + ".part"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(env, fh, indent=2, ensure_ascii=False)
    os.replace(tmp, path)
    return path


def load(path: str, tool: str = "") -> dict:
    """Reads the envelope and checks that it is a result of this tool.

    Loading another tool's result would fill the form with fields that are not
    its own, so it is better to say it outright.
    """
    with open(path, encoding="utf-8") as fh:
        env = json.load(fh)
    if not isinstance(env, dict) or "tool" not in env or "result" not in env:
        raise ValueError("to nie jest zapisany wynik programu")
    if env.get("schema", 0) > SCHEMA:
        raise ValueError("plik zapisano nowszą wersją programu — zaktualizuj program")
    if tool and env["tool"] != tool:
        known = TOOLS.get(env["tool"], (env["tool"], env["tool"]))[0]
        raise ValueError(f"to jest wynik innego narzędzia ({known})")
    return env


# ══════════════════════════════════════════════════════════════════════════════
#  WHERE TO SAVE
# ══════════════════════════════════════════════════════════════════════════════
def default_dir(project_dir: str = "", results_dir: str = "") -> str:
    """The folder for tool results.

    When a project is open — a subfolder of the project, so that a year from now
    everything for a given study (primers, the oligo analysis, the Sanger plan)
    sits in one place. Without a project — a shared folder next to the results.
    """
    base = project_dir or results_dir or "."
    return os.path.join(base, DIR_NAME)


def suggest_name(tool: str, label: str = "", when: Optional[datetime.datetime] = None) -> str:
    """The file name: the tool, the label and the time — so that a file listing
    reads well without opening anything.

    The time includes seconds, because two analyses of the same kind can be
    created in the same minute, and the second must not overwrite the first.
    """
    when = when or datetime.datetime.now()
    safe = re.sub(r"[^A-Za-z0-9_.-]+", "-", (label or "").strip()).strip("-")[:40]
    parts = [tool, safe, when.strftime("%Y%m%d-%H%M%S")]
    return "-".join(p for p in parts if p) + EXT


def unique_path(folder: str, name: str) -> str:
    """A path that does not exist yet — a number is appended to the name.

    Seconds in the name are almost always enough, but "almost" is no way to
    protect someone else's analysis from being lost.
    """
    path = os.path.join(folder, name)
    if not os.path.exists(path):
        return path
    stem = name[:-len(EXT)] if name.endswith(EXT) else name
    for i in range(2, 1000):
        cand = os.path.join(folder, f"{stem}-{i}{EXT}")
        if not os.path.exists(cand):
            return cand
    raise OSError("nie udało się znaleźć wolnej nazwy pliku")


def same_input_path(folder: str, env: dict) -> str:
    """The path of a stored analysis with THE SAME input and settings (or "").

    Results save themselves after every run. Without this, clicking repeatedly
    on the same input would leave dozens of identical files; computing something
    different still creates a new analysis.
    """
    want = (env.get("tool", ""), env.get("input"), env.get("settings"))
    try:
        names = sorted(os.listdir(folder), reverse=True)
    except OSError:
        return ""
    for name in names:
        if not name.endswith(EXT):
            continue
        p = os.path.join(folder, name)
        try:
            with open(p, encoding="utf-8") as fh:
                old = json.load(fh)
        except (OSError, ValueError):
            continue
        if (old.get("tool", ""), old.get("input"), old.get("settings")) == want:
            return p
    return ""


def listing(folder: str) -> List[dict]:
    """The stored results in a folder: file name, tool, label, date (without
    reading the whole file — the listing has to work with many large files
    too)."""
    out = []
    try:
        names = sorted(os.listdir(folder), reverse=True)
    except OSError:
        return out
    for name in names:
        if not name.endswith(EXT):
            continue
        p = os.path.join(folder, name)
        try:
            with open(p, encoding="utf-8") as fh:
                env = json.load(fh)
            out.append({"path": p, "file": name, "tool": env.get("tool", "?"),
                        "label": env.get("label", ""), "saved": env.get("saved", ""),
                        "program": env.get("program", "")})
        except (OSError, ValueError):
            continue
    return out


def _short(x: Any, n: int = 44, en: bool = False) -> str:
    """A value on one line — long sequences are shortened, because the preview is
    meant to be readable."""
    if x is None or x == "":
        return ""
    if isinstance(x, bool):
        return ("yes" if x else "no") if en else ("tak" if x else "nie")
    if isinstance(x, float):
        s = f"{x:g}"
    else:
        s = str(x)
    s = " ".join(s.split())
    return s if len(s) <= n else s[:n - 1] + "…"


def fields(env: dict, en: bool = False) -> List[Tuple[str, str]]:
    """A flat list of "what went in and with which settings" for the analysis
    preview.

    We show exactly what is in the file — that makes it visible whether two
    analyses differ in their input or only in their settings.
    """
    out: List[Tuple[str, str]] = []
    for part in ("input", "settings"):
        for k, v in (env.get(part) or {}).items():
            if isinstance(v, dict):
                txt = ", ".join(f"{a}={_short(b, 18, en)}" for a, b in v.items()
                                if _short(b, 18, en))
            elif isinstance(v, (list, tuple)):
                txt = ", ".join(_short(x, 28, en) for x in v if _short(x, 28, en))
            else:
                txt = _short(v, en=en)
            if txt:
                out.append((k, _short(txt, 72)))
    return out


# ══════════════════════════════════════════════════════════════════════════════
#  REPRODUCING: DID THE SAME THING COME OUT
# ══════════════════════════════════════════════════════════════════════════════
def _diff(a: Any, b: Any, path: str = "", out: Optional[List[str]] = None) -> List[str]:
    """The paths of the fields that differ. Fields in VOLATILE are skipped — a
    timestamp always changes and does not mean the result is different."""
    out = [] if out is None else out
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k in VOLATILE:
                continue
            kp = f"{path}.{k}" if path else k
            if k not in a:
                out.append(f"{kp}: pojawiło się")
            elif k not in b:
                out.append(f"{kp}: zniknęło")
            else:
                _diff(a[k], b[k], kp, out)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append(f"{path}: liczba pozycji {len(a)} → {len(b)}")
        for i, (x, y) in enumerate(zip(a, b)):
            _diff(x, y, f"{path}[{i}]", out)
    elif isinstance(a, float) and isinstance(b, (int, float)):
        if abs(a - float(b)) > 1e-9:
            out.append(f"{path}: {a} → {b}")
    elif a != b:
        out.append(f"{path}: {a!r} → {b!r}")
    return out


def compare(saved: dict, fresh_result: dict) -> dict:
    """Whether what was computed now agrees with what was stored.

    Returns: same (bool), diff (the list of differences), toolchain (the list of
    version changes), program (a change of the program version). When the result
    differs, the version changes are the first place to look for the reason.
    """
    from gyracore_primer.engine.design import toolchain
    diff = _diff(saved.get("result") or {}, fresh_result or {})
    old_tc, new_tc = saved.get("toolchain") or {}, toolchain()
    tc = [f"{k}: {old_tc.get(k, '—')} → {new_tc.get(k, '—')}"
          for k in sorted(set(old_tc) | set(new_tc))
          if old_tc.get(k) != new_tc.get(k) and k != "system"]
    return {"same": not diff, "diff": diff, "toolchain": tc,
            "program": (saved.get("program_version", ""), new_tc.get("program", "")),
            "saved": saved.get("saved", "")}


def summary(cmp_result: dict, en: bool = False) -> str:
    """One sentence about the comparison — to show in the window."""
    n = len(cmp_result["diff"])
    tc = cmp_result["toolchain"]
    if cmp_result["same"]:
        base = ("Wynik zgadza się z zapisanym." if not en
                else "The result matches the saved one.")
        if tc:
            base += (" Wersje narzędzi zmieniły się, mimo to wynik jest ten sam: "
                     if not en else
                     " Tool versions changed, yet the result is the same: ") + "; ".join(tc)
        return base
    base = (f"Wynik różni się od zapisanego w {n} miejscach." if not en
            else f"The result differs from the saved one in {n} places.")
    if tc:
        base += (" Zmieniły się wersje: " if not en else " Versions that changed: ") \
            + "; ".join(tc)
    else:
        base += (" Wersje narzędzi są te same — różnica bierze się ze zmiany w programie."
                 if not en else
                 " Tool versions are identical — the difference comes from a change in the "
                 "program.")
    return base


# ══════════════════════════════════════════════════════════════════════════════
#  VERSIONS: OVERWRITING KEEPS THE PREVIOUS RESULT IF IT DIFFERS
# ══════════════════════════════════════════════════════════════════════════════
#: podfolder z poprzednimi wersjami tego samego zapisu
VERSIONS = "versions"


def differs(a: dict, b: dict) -> bool:
    """Whether two records differ in anything beyond the timestamps (VOLATILE)."""
    return bool(_diff(a, b))


def changes(a: dict, b: dict) -> List[str]:
    """How two records differ — one line per field (to be shown)."""
    return _diff(a or {}, b or {})


def _when(data: dict) -> str:
    """When this record was made — the first of the fields that says so."""
    for k in ("saved", "generated", "date", "checked"):
        v = (data or {}).get(k)
        if isinstance(v, str) and v.strip():
            return v.strip()
    return ""


def _split_ext(base: str):
    if base.endswith(EXT):
        return base[:-len(EXT)], EXT
    return os.path.splitext(base)


def keep_version(path: str, old: dict, new: dict) -> str:
    """Moves the previous contents of the file into the versions/ subfolder.

    The rule across the program: **overwriting keeps the previous result when
    the new one differs from it; when the same thing comes out, nothing is
    added.** That way clicking repeatedly does not multiply files, while a rerun
    that gave something else (newer data, a different program version) leaves a
    trace that can be returned to.

    Returns the path of the stored copy, or "" (when the same thing came out).
    """
    if not old or not differs(old, new):
        return ""
    folder = os.path.join(os.path.dirname(os.path.abspath(path)), VERSIONS)
    stem, ext = _split_ext(os.path.basename(path))
    stamp = re.sub(r"[^0-9]", "", _when(old))[:12]
    dest = os.path.join(folder, f"{stem}-{stamp or 'x'}{ext}")
    n = 2
    while os.path.exists(dest):
        dest = os.path.join(folder, f"{stem}-{stamp or 'x'}-{n}{ext}")
        n += 1
    os.makedirs(folder, exist_ok=True)
    tmp = dest + ".part"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(old, fh, indent=2, ensure_ascii=False)
    os.replace(tmp, dest)
    return dest


def version_list(path: str) -> List[dict]:
    """The previous versions of this record, newest first: path, date, program
    version."""
    folder = os.path.join(os.path.dirname(os.path.abspath(path)), VERSIONS)
    stem, ext = _split_ext(os.path.basename(path))
    out: List[dict] = []
    try:
        names = os.listdir(folder)
    except OSError:
        return out
    for name in sorted(names, reverse=True):
        if not (name.startswith(stem + "-") and name.endswith(ext)):
            continue
        p = os.path.join(folder, name)
        try:
            with open(p, encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError):
            continue
        out.append({"path": p, "file": name, "when": _when(data),
                    "program": data.get("program", ""),
                    "label": data.get("label", "")})
    out.sort(key=lambda x: x["when"], reverse=True)
    return out


def delete_version(path: str) -> bool:
    """Deletes one stored version (the record itself and its other versions
    stay)."""
    try:
        if os.path.basename(os.path.dirname(os.path.abspath(path))) != VERSIONS:
            return False                     # only from the versions subfolder
        os.remove(path)
        return True
    except OSError:
        return False
