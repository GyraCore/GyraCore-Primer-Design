# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""
gyracore_primer/data/projects.py — GyraCore Primer Design projects.

A project = a folder inside the "projects folder" (results/ by default) with a
project.json file and one subfolder per gene (primers.json, reports). Genes can
be added to a project; the project settings (strategy, profile, reaction
conditions...) are stored so that every gene in the project is computed the
same way.
"""

import datetime
import json
import os
import re
from typing import List, Optional

META = "project.json"
# the project subfolder for the analyses of the extra tools (one analysis = one
# file);
# folders created by the program have English names — see CLAUDE.md
TOOLS_DIR = "tools"
# design strategies -> project subfolders (each strategy has its own results and
# reports)
MODE_DIRS = {"pan": "pan-isoform", "main": "main-variant"}
# names from before version 1.18.0 (moved on start by data/migrate.py; still read)
LEGACY_MODE_DIRS = {"pan": "pan-izoformowa", "main": "wariant-glowny"}


def is_mode_dir(name: str) -> bool:
    """Whether a folder (name) is a strategy folder inside a project."""
    return name in MODE_DIRS.values() or name in LEGACY_MODE_DIRS.values()

# settings that must be shared by every gene in the project
# (the strategies are separate — a project may have both)
SCIENTIFIC_KEYS = ("profile", "amplicon_min", "amplicon_max", "lab_mg",
                   "lab_primer_nm", "lab_dntp", "lab_mv", "lab_ta", "ignore_predicted",
                   "require_main_specific", "source", "snp_check", "probe", "organism",
                   "material", "probe_type", "data_version", "host_name", "detection")
KEY_LABELS = {"profile": "profil", "amplicon_min": "amplikon min",
              "amplicon_max": "amplikon max", "lab_mg": "Mg²⁺", "lab_primer_nm": "starter nM",
              "lab_dntp": "dNTP", "lab_mv": "K⁺/Na⁺", "lab_ta": "Ta",
              "ignore_predicted": "pomijanie XM_/XR_",
              "require_main_specific": "tylko pary spełniające kryterium",
              "source": "źródło sekwencji", "snp_check": "kontrola SNP",
              "probe": "sonda TaqMan", "organism": "organizm", "material": "materiał / RT", "probe_type": "rodzaj sondy",
              "data_version": "wersja danych", "host_name": "gospodarz",
              "detection": "detekcja produktu"}


def safe_name(name: str) -> str:
    """The project name as a folder name — without characters Windows forbids.

    Returns an empty string for a name that cannot become a folder (a lone dot,
    "..", only spaces). An empty result means "impossible" and the caller has to
    check it — otherwise `project_dir` would point at the projects folder itself.
    """
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", (name or "").strip())
    s = re.sub(r"\s+", " ", s).strip(" .")
    return s[:80].strip(" .")


DELETED_MARK = ".hf_deleted"      # project deleted, but some files were locked


def delete_project(path: str, retries: int = 3) -> List[str]:
    """Deletes the project folder. It first marks the project as deleted
    (DELETED_MARK) — the project list then skips it even when some files are
    locked (Windows: a file open in Excel, OneDrive, an antivirus). Read-only
    files are unlocked, locked ones are retried. Returns the list of files that
    could not be removed (they are removed on the next start: cleanup_deleted)."""
    import shutil
    import stat
    import time
    if not os.path.isdir(path):
        return []
    try:
        with open(os.path.join(path, DELETED_MARK), "w", encoding="utf-8") as fh:
            fh.write(_now())
    except OSError:
        pass
    failed: List[str] = []

    def onerror(func, p, _exc):
        try:
            os.chmod(p, stat.S_IWRITE)
            func(p)
        except OSError:
            failed.append(p)
    for attempt in range(retries):
        failed.clear()
        shutil.rmtree(path, onerror=onerror)
        if not os.path.exists(path):
            return []
        time.sleep(0.4 * (attempt + 1))
    # files stayed locked: the mark has to remain, or the project would come back
            # to the list
    try:
        os.makedirs(path, exist_ok=True)
        with open(os.path.join(path, DELETED_MARK), "w", encoding="utf-8") as fh:
            fh.write(_now())
    except OSError:
        pass
    return [f for f in failed if os.path.isfile(f)]


def cleanup_deleted(base: str) -> None:
    """On start: finish deleting the projects marked as deleted."""
    if not base or not os.path.isdir(base):
        return
    for sub in os.listdir(base):
        d = os.path.join(base, sub)
        if os.path.isfile(os.path.join(d, DELETED_MARK)):
            delete_project(d, retries=1)


def project_dir(base: str, name: str) -> str:
    """The folder of the project with this name. For a name that cannot be
    written it raises ValueError — it never returns the projects folder itself."""
    folder = safe_name(name)
    if not folder:
        raise ValueError("tej nazwy nie da się zapisać jako folder")
    return os.path.join(base, folder)


def _now() -> str:
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M")


def load(path: str) -> Optional[dict]:
    try:
        with open(os.path.join(path, META), encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def _genes_in(path: str) -> List[str]:
    out = []
    try:
        for sub in sorted(os.listdir(path)):
            if os.path.isfile(os.path.join(path, sub, "primers.json")):
                out.append(sub)
    except OSError:
        pass
    return out


def _legacy_mode(path: str, meta: Optional[dict]) -> Optional[str]:
    """A project from before version 1.1 (genes straight in the folder) — its
    strategy."""
    st = (meta or {}).get("settings") or {}
    if st.get("mode") in MODE_DIRS:
        return st["mode"]
    for g in _genes_in(path):
        try:
            with open(os.path.join(path, g, "primers.json"), encoding="utf-8") as fh:
                m = json.load(fh).get("mode")
            if m in MODE_DIRS:
                return m
        except (OSError, ValueError):
            pass
    return None


def mode_dirs(path: str, meta: Optional[dict] = None) -> dict:
    """{strategy: folder with that strategy's results} inside a project."""
    out = {}
    if _genes_in(path):
        m = _legacy_mode(path, meta)
        if m:
            out[m] = path
    for dirs in (MODE_DIRS, LEGACY_MODE_DIRS):
        for m, sub in dirs.items():
            d = os.path.join(path, sub)
            if m not in out and _genes_in(d):
                out[m] = d
    return out


def target_dir(path: str, mode: str) -> str:
    """The folder that the results of a given strategy go to."""
    existing = mode_dirs(path, load(path))
    return existing.get(mode) or os.path.join(path, MODE_DIRS[mode])


def gene_symbols(path: str) -> List[str]:
    genes = set()
    for d in mode_dirs(path, load(path)).values():
        genes.update(_genes_in(d))
    return sorted(genes)


def list_projects(base: str) -> List[dict]:
    """The projects in the projects folder; newer ones first. Result folders
    without project.json (earlier runs) are shown as projects too."""
    items = []
    if not base or not os.path.isdir(base):
        return items
    from gyracore_primer.data import runs
    reserved = {n.lower() for n in runs.reserved_names()}
    for sub in os.listdir(base):
        d = os.path.join(base, sub)
        if not os.path.isdir(d) or os.path.exists(os.path.join(d, DELETED_MARK)):
            continue                                   # project deleted
        if sub.lower() in reserved:
            continue                                   # sets of the standalone tools
        meta = load(d)
        mdirs = mode_dirs(d, meta)
        genes = gene_symbols(d)
        if meta is None and not mdirs and not os.path.isdir(os.path.join(d, TOOLS_DIR)):
            continue
        meta = meta or {}
        try:
            mtime = datetime.datetime.fromtimestamp(os.path.getmtime(d)).strftime(
                "%Y-%m-%d %H:%M")
        except OSError:
            mtime = ""
        items.append({"name": meta.get("name") or sub, "dir": d, "genes": genes,
                      "n_genes": len(genes),
                      "modes": [m for m in ("main", "pan") if m in mdirs],
                      "mode_dirs": mdirs,
                      "updated": meta.get("updated") or mtime,
                      "created": meta.get("created") or mtime,
                      "settings": meta.get("settings") or {}, "legacy": not meta,
                      "queries": meta.get("queries") or [],
                      "version": meta.get("program_version", ""),
                      "n_analyses": n_analyses(d),
                      "activity": meta.get("activity") or []})
    items.sort(key=lambda x: x["updated"], reverse=True)
    return items


def start_page(base: str) -> str:
    """The page the program should open on.

    With projects — "Project", because work starts by choosing one. With no
    project at all the projects page is empty and explains nothing; then the
    better entry point is "About": what the program does, what it does not do
    and on what terms it is made available.
    """
    try:
        return "project" if list_projects(base) else "about"
    except OSError:
        return "project"


def create(base: str, name: str) -> str:
    """Creates a project with the given name and returns its folder.

    The project is created before anything is computed — because the project
    owns the analyses, not the other way round. The user gives the name; the
    program does not invent one, so that a year later it is still clear what the
    project was about.
    """
    name = (name or "").strip()
    if not name:
        raise ValueError("podaj nazwę projektu")
    if not safe_name(name):
        raise ValueError("tej nazwy nie da się zapisać jako folder")
    from gyracore_primer.data import runs
    if runs.is_reserved(name):
        raise ValueError("ta nazwa jest zajęta przez folder narzędzia")
    path = project_dir(base, name)
    if os.path.exists(os.path.join(path, DELETED_MARK)):
        raise ValueError("projekt o tej nazwie jest w trakcie usuwania")
    if load(path) is not None:
        raise ValueError("projekt o tej nazwie już istnieje")
    os.makedirs(path, exist_ok=True)
    from gyracore_primer.version import VERSION
    meta = {"name": name, "created": _now(), "updated": _now(), "runs": [],
            "queries": [], "modes": [], "program_version": VERSION}
    _write(path, meta)
    return path


def _write(path: str, meta: dict) -> None:
    """Writing project.json — one place, so the creation date cannot be lost."""
    meta.setdefault("created", _now())
    os.makedirs(path, exist_ok=True)
    with open(os.path.join(path, META), "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=2, ensure_ascii=False)


def touch(path: str, what: str = "") -> None:
    """Records a change in the project: when it was modified and what caused it.

    A project has to remember not only when it was created, but also when
    something happened in it — otherwise the project list does not say what was
    worked on most recently.
    """
    meta = load(path)
    if meta is None:
        return
    meta["updated"] = _now()
    if what:
        hist = [h for h in (meta.get("activity") or []) if h.get("what") != what]
        hist.append({"what": what, "date": meta["updated"]})
        meta["activity"] = hist[-40:]
    _write(path, meta)


def tools_dir(path: str, tool: str = "") -> str:
    """The folder of a tool's analyses in a project (created on the first save)."""
    return os.path.join(path, TOOLS_DIR, tool) if tool else os.path.join(path, TOOLS_DIR)


def analyses(path: str) -> dict:
    """The tool analyses in a project: {tool: [file descriptions]}.

    Tools with nothing in them are left out, so the preview shows only what the
    project really holds.
    """
    from gyracore_primer.assays import results as R
    out = {}
    for tool in R.TOOLS:
        got = R.listing(tools_dir(path, tool))
        if got:
            out[tool] = got
    return out


def n_analyses(path: str) -> int:
    return sum(len(v) for v in analyses(path).values())


def settings_of(overrides: dict) -> dict:
    out = {k: overrides.get(k) for k in SCIENTIFIC_KEYS}
    if not out.get("probe"):
        out["probe_type"] = None           # the probe type matters only when there is a probe
    return out


# ══════════════════════════════════════════════════════════════════════════════
#  DANE REFERENCYJNE PROJEKTU
# ══════════════════════════════════════════════════════════════════════════════
# A project remembers not only the SETTINGS but also the DATA the primers were
# computed on:
# the organism, the release version and the exact files. Without that, after a
# newer RefSeq
# is downloaded an old project would be computed on something else than before,
# without saying
# a word. The data is kept per version (data/organisms/<Species>/<version>), so
# the old
# version is usually still on disk and it is possible to go back to it.
DATA_META = "data"


def data_binding(org: Optional[dict], cfg: Optional[dict] = None,
                 data_version: str = "") -> dict:
    """The data of one run: what and where from, plus the paths to the files."""
    org, cfg = org or {}, cfg or {}
    return {
        "organism": org.get("name", ""),
        "species": org.get("species") or org.get("slug", "").split("/")[0],
        "slug": org.get("slug", ""),
        "release": org.get("release", ""),
        "assembly": org.get("assembly", ""),
        "data_version": data_version,
        "source": cfg.get("source", ""),
        "folder": cfg.get("local_folder", ""),
        "index": cfg.get("local_index", ""),
        "blast_db": cfg.get("blast_db", ""),
        "genome_db": cfg.get("genome_db", ""),
        # the full organism profile: without it there would be no way back to this
            # data,
        # and the name alone does not say which release and which addresses it came from
        "org": dict(org),
        "recorded": _now(),
    }


def set_data(path: str, data: dict) -> None:
    """Zapisuje opis danych w projekcie (pierwsze uruchomienie go ustala)."""
    meta = load(path)
    if meta is None:
        return
    meta[DATA_META] = dict(data or {})
    _write(path, meta)


def data_of(path: str) -> dict:
    return dict(((load(path) or {}).get(DATA_META)) or {})


def data_available(data: Optional[dict]) -> bool:
    """Whether the data the project was computed on is still on disk."""
    data = data or {}
    if (data.get("source") or "") != "local":
        return True   # a project from before 4.0.0, computed straight from NCBI — nothing to look for
    folder, index = data.get("folder") or "", data.get("index") or ""
    if index:
        return os.path.isfile(index)
    return bool(folder) and os.path.isdir(folder)


#: the fields whose difference really changes the result (the rest are paths to
#: the same thing)
DATA_IDENTITY = ("organism", "data_version", "source")


def data_state(saved: Optional[dict], now: Optional[dict]) -> str:
    """\"none\" — the project has no recorded data yet; \"same\" — the same data;
    \"changed\" — different, but the project's data is on disk; \"missing\" —
    different and not there."""
    saved = saved or {}
    if not saved.get("data_version") and not saved.get("organism"):
        return "none"
    now = now or {}
    if all(saved.get(k, "") == now.get(k, "") for k in DATA_IDENTITY):
        return "same"
    return "changed" if data_available(saved) else "missing"


def data_differences(saved: Optional[dict], now: Optional[dict]) -> List[str]:
    """How the data in the program differs from the data the project was computed
    on."""
    saved, now, out = saved or {}, now or {}, []
    labels = {"organism": "organizm", "data_version": "wersja danych",
              "source": "źródło sekwencji"}
    for k in DATA_IDENTITY:
        a, b = saved.get(k, ""), now.get(k, "")
        if a != b:
            out.append(f"{labels[k]}: {a or '—'} → {b or '—'}")
    return out


def mode_label(modes) -> str:
    names = {"pan": "pan-izoformowa", "main": "wariant główny"}
    return " + ".join(names[m] for m in ("main", "pan") if m in (modes or [])) or "—"


def differences(project: dict, settings: dict) -> List[str]:
    """The scientific settings in which a new run differs from the project."""
    old = project.get("settings") or {}
    out = []
    for k in SCIENTIFIC_KEYS:
        if k in old and old.get(k) != settings.get(k):
            out.append(f"{KEY_LABELS.get(k, k)}: {old.get(k)} → {settings.get(k)}")
    return out


def save_after_run(path: str, name: str, settings: dict, queries, version: str,
                   modes=None, data: Optional[dict] = None) -> dict:
    meta = load(path) or {"name": name, "created": _now(), "runs": [], "queries": []}
    meta["name"] = name
    meta["updated"] = _now()
    meta["settings"] = settings
    meta["modes"] = sorted(set(meta.get("modes") or []) | set(modes or []) |
                           set(mode_dirs(path, meta)))
    meta["program_version"] = version
    q_all = list(meta.get("queries") or [])
    for q in queries:
        q = list(q)
        item = [q[0], q[1] if len(q) > 1 else None] + ([q[2]] if len(q) > 2 and q[2] else [])
        # new gene options (accession, region, primers to check) replace the previous ones
        q_all = [x for x in q_all if x[0].upper() != q[0].upper()]
        q_all.append(item)
    meta["queries"] = q_all
    if data:
        # the project follows the data of the last run: if the user deliberately
        # computed it on a newer release, that release is the project's data from now on
        meta[DATA_META] = dict(data)
    meta.setdefault("runs", []).append({"date": _now(), "genes": [q[0] for q in queries],
                                        "modes": list(modes or []),
                                        "program_version": version,
                                        "data_version": (data or {}).get("data_version", "")})
    _write(path, meta)
    return meta
