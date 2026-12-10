# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""
gyracore_primer/data/migrate.py — one-time migration of folder and file names to English.

Before version 1.18.0 the program created folders with Polish names. On start
the existing folders are renamed in place (instant, nothing is downloaded or
recomputed), and paths stored in the user's settings are updated:

    dane/                      -> data/
    dane/organizmy/            -> data/organisms/
    <data folder>/zrodla/      -> <data folder>/sources/
    wyniki/                    -> results/
    <project>/pan-izoformowa/  -> <project>/pan-isoform/
    <project>/wariant-glowny/  -> <project>/main-variant/
    <project>/raport_projektu.html -> <project>/project_report.html
    <tool>/bez-nazwy/              -> <tool>/unnamed/        (since 4.6.6)

Version 1.26.0 keeps several versions of an organism's data side by side:

    data/{refseq_rna.sqlite,sources,blast}   (human)
        -> data/organisms/Homo_sapiens/GRCh38_downloaded_<date>/
    data/organisms/Mus_musculus_GRCm39/
        -> data/organisms/Mus_musculus/GRCm39_downloaded_<date>/
    data/organisms/custom_<name>_<version>/
        -> data/organisms/<name>/custom_<version>/

(<date> = when the index was built — the annotation release of data downloaded
before 1.26.0 is not known). Organism profiles and paths in the settings follow.

Version 4.0.0 removed computing straight from NCBI Entrez: the program only
designs on data that is on disk. Settings left over from the online mode are
dropped on start (``source``, ``email``, ``api_key``, ``remember_api_key``) and
the window explains it once to users who had the online mode selected.

Files inside old result folders (e.g. raport_zbiorczy.pdf) are left as they
are, so the links in their old HTML reports keep working; a new run in the
same folder writes the English names and removes the old copies.
If a folder cannot be renamed (e.g. it is open in another program), the old
name keeps working and the migration is retried on the next start.
"""

import datetime
import json
import os
import re
import sqlite3
from typing import Dict, List, Tuple

DATA_DIR, LEGACY_DATA_DIR = "data", "dane"
RESULTS_DIR, LEGACY_RESULTS_DIR = "results", "wyniki"
ORG_DIR, LEGACY_ORG_DIR = "organisms", "organizmy"
SOURCES_DIR, LEGACY_SOURCES_DIR = "sources", "zrodla"
MODE_DIRS = {"pan": "pan-isoform", "main": "main-variant"}
LEGACY_MODE_DIRS = {"pan": "pan-izoformowa", "main": "wariant-glowny"}
PROJECT_REPORT, LEGACY_PROJECT_REPORT = "project_report.html", "raport_projektu.html"
UNNAMED_RUN, LEGACY_UNNAMED_RUN = "unnamed", "bez-nazwy"


def pick(base: str, name: str, legacy: str) -> str:
    """Folder under the English name, or the old one if only that exists."""
    new, old = os.path.join(base, name), os.path.join(base, legacy)
    return old if not os.path.exists(new) and os.path.isdir(old) else new


def _mv(old: str, new: str, done: List[Tuple[str, str]], log: List[str]) -> bool:
    if not os.path.exists(old) or os.path.exists(new):
        return False
    try:
        os.rename(old, new)
    except OSError as e:
        log.append(f"cannot rename {old} -> {new}: {e}")
        return False
    done.append((old, new))
    log.append(f"renamed {old} -> {new}")
    return True


def _data_tree(data: str, done, log):
    if not os.path.isdir(data):
        return
    _mv(os.path.join(data, LEGACY_ORG_DIR), os.path.join(data, ORG_DIR), done, log)
    roots = [data]
    orgs = pick(data, ORG_DIR, LEGACY_ORG_DIR)
    if os.path.isdir(orgs):
        roots += [os.path.join(orgs, d) for d in sorted(os.listdir(orgs))
                  if os.path.isdir(os.path.join(orgs, d))]
    for r in roots:
        _mv(os.path.join(r, LEGACY_SOURCES_DIR), os.path.join(r, SOURCES_DIR), done, log)


def _projects(base: str, done, log):
    if not base or not os.path.isdir(base):
        return
    for sub in sorted(os.listdir(base)):
        p = os.path.join(base, sub)
        if not os.path.isdir(p):
            continue
        for m, old in LEGACY_MODE_DIRS.items():
            _mv(os.path.join(p, old), os.path.join(p, MODE_DIRS[m]), done, log)
        _mv(os.path.join(p, LEGACY_PROJECT_REPORT), os.path.join(p, PROJECT_REPORT), done, log)
        _runs(p, done, log)
    _runs(base, done, log)


def _runs(base: str, done, log) -> None:
    """The folder of an unnamed set: bez-nazwy/ -> unnamed/ (since 4.6.6).

    The sets live in ``<base>/<tool>/<name>``, and ``<base>`` is either the
    projects folder or one project's folder, so we look one level deeper. The
    name stored in run.json is rewritten together with the folder — otherwise
    the list of sets would show the old name next to the new folder.
    """
    from gyracore_primer.data import runs
    if not base or not os.path.isdir(base):
        return
    for tool in sorted(runs.TOOL_DIRS.values()):
        old_dir = os.path.join(base, tool, LEGACY_UNNAMED_RUN)
        if not os.path.isdir(old_dir):
            continue
        new_dir = os.path.join(base, tool, UNNAMED_RUN)
        if not _mv(old_dir, new_dir, done, log):
            continue
        meta = os.path.join(new_dir, runs.META)
        try:
            with open(meta, encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError):
            continue
        if data.get("name") == LEGACY_UNNAMED_RUN:
            data["name"] = UNNAMED_RUN
            try:
                with open(meta, "w", encoding="utf-8") as fh:
                    json.dump(data, fh, indent=2, ensure_ascii=False)
            except OSError as e:
                log.append(f"{meta}: {e}")


def _variants(path: str) -> List[str]:
    """The same path as stored by the window (Windows) and as seen from WSL."""
    out = [path]
    m = re.match(r"^([A-Za-z]):[\\/](.*)$", path)
    if m:
        out.append(f"/mnt/{m.group(1).lower()}/" + m.group(2).replace("\\", "/"))
    m = re.match(r"^\\\\(?:wsl\$|wsl\.localhost)\\[^\\]+\\?(.*)$", path)
    if m:
        out.append("/" + m.group(1).replace("\\", "/"))
    return out


def _rewrite(value, pairs):
    """Replaces the start of the paths one change at a time, in the order the
    renames happened (e.g. dane -> data, then data/organizmy -> data/organisms)."""
    if isinstance(value, str):
        for old, new in pairs:
            for sep in ("/", "\\"):
                o = old.replace("\\", sep).replace("/", sep)
                n = new.replace("\\", sep).replace("/", sep)
                low = value.lower()
                if low == o.lower():
                    value = n
                elif low.startswith(o.lower() + sep):
                    value = n + value[len(o):]
        return value
    if isinstance(value, list):
        return [_rewrite(v, pairs) for v in value]
    if isinstance(value, dict):
        return {k: _rewrite(v, pairs) for k, v in value.items()}
    return value


def _pairs(done):
    return [(o, n) for a, b in done for o, n in zip(_variants(a), _variants(b))]


def _update_settings(path: str, done, log):
    if not done or not path or not os.path.isfile(path):
        return
    try:
        with open(path, encoding="utf-8") as fh:
            cfg = json.load(fh)
    except (OSError, ValueError):
        return
    new_cfg = _rewrite(cfg, _pairs(done))
    if new_cfg != cfg:
        try:
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(new_cfg, fh, ensure_ascii=False, indent=2)
            log.append(f"updated paths in {path}")
        except OSError as e:
            log.append(f"cannot update {path}: {e}")


INDEX = "refseq_rna.sqlite"
HUMAN_ROOT_ENTRIES = (INDEX, SOURCES_DIR, LEGACY_SOURCES_DIR, "blast")


def _safe(s: str) -> str:
    """The same sanitisation as in the organism profiles (one place)."""
    from gyracore_primer.data import organisms
    return organisms.safe_part(s)


def _downloaded_tag(folder: str) -> str:
    """\"downloaded_YYYY-MM-DD\" — the date the index was built (or the folder
    modified)."""
    date = ""
    idx = os.path.join(folder, INDEX)
    if os.path.isfile(idx):
        try:
            con = sqlite3.connect(f"file:{idx}?mode=ro", uri=True)
            row = con.execute("SELECT value FROM meta WHERE key='built'").fetchone()
            con.close()
            date = (row[0] if row else "")[:10]
        except sqlite3.Error:
            date = ""
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", date):
        try:
            date = datetime.date.fromtimestamp(os.path.getmtime(folder)).isoformat()
        except OSError:
            date = datetime.date.today().isoformat()
    return "downloaded_" + date


def _index_organism(folder: str) -> str:
    try:
        con = sqlite3.connect(f"file:{os.path.join(folder, INDEX)}?mode=ro", uri=True)
        row = con.execute("SELECT value FROM meta WHERE key='organism'").fetchone()
        con.close()
        return row[0] if row else ""
    except sqlite3.Error:
        return ""


def _move_group(pairs, done, log) -> bool:
    """Moves several entries together; on an error it moves back the ones already
    done."""
    moved = []
    for old, new in pairs:
        if _mv(old, new, done, log):
            moved.append((old, new))
        elif os.path.exists(old):
            for o, n in reversed(moved):
                try:
                    os.rename(n, o)
                    done.remove((o, n))
                except (OSError, ValueError):
                    pass
            return False
    return True


def _versions(data: str, settings_path: str, done, log) -> None:
    """Organism data from before 1.26.0 -> version folders (Species/version)."""
    if not os.path.isdir(data):
        return
    try:
        with open(settings_path, encoding="utf-8") as fh:
            cfg = json.load(fh)
    except (OSError, ValueError, TypeError):
        cfg = {}
    from gyracore_primer.data import organisms
    orgs = pick(data, ORG_DIR, LEGACY_ORG_DIR)
    profs = [p for p in (cfg.get("my_organisms") or []) if isinstance(p, dict)]
    cur = cfg.get("organism") if isinstance(cfg.get("organism"), dict) else None
    known = {p.get("slug", ""): p for p in profs + ([cur] if cur else [])}
    slug_map: Dict[str, dict] = {}            # stary slug -> nowy profil
    # 1) human in the main data folder
    entries = [e for e in HUMAN_ROOT_ENTRIES if os.path.exists(os.path.join(data, e))]
    if os.path.isfile(os.path.join(data, INDEX)) or \
            any(e in entries for e in (SOURCES_DIR, LEGACY_SOURCES_DIR, "blast")):
        tag = _downloaded_tag(data)
        new_slug = f"Homo_sapiens/GRCh38_{tag}"
        dest = os.path.join(orgs, "Homo_sapiens", f"GRCh38_{tag}")
        if not os.path.exists(dest):
            os.makedirs(dest, exist_ok=True)
            if _move_group([(os.path.join(data, e), os.path.join(dest, e)) for e in entries],
                           done, log):
                slug_map[""] = dict(organisms.HUMAN, slug=new_slug, release=tag,
                                    select="MANE Select")
            else:
                try:
                    os.rmdir(dest)
                except OSError:
                    pass
    # 2) other organisms and custom ones: data/organisms/<slug>/ -> <Species>/<version>/
    if os.path.isdir(orgs):
        for d in sorted(os.listdir(orgs)):
            p = os.path.join(orgs, d)
            if not os.path.isdir(p):
                continue
            prof = known.get(d)
            old_style = os.path.isfile(os.path.join(p, INDEX)) or prof is not None \
                or d.startswith("custom_")
            if not old_style:
                continue
            prof = dict(prof or {})
            name = prof.get("name") or _index_organism(p)
            if not name:
                continue
            species = organisms.species_slug(name)
            if prof.get("source") == "custom" or d.startswith("custom_"):
                ver = prof.get("assembly_name") or d[len("custom_" + species) + 1:] or "v"
                new_slug = f"{species}/custom_{_safe(ver)}"
                prof.update(source="custom", release=ver)
            else:
                asm = prof.get("assembly_name") or d[len(species) + 1:] or "genome"
                tag = _downloaded_tag(p)
                new_slug = f"{species}/{_safe(asm)}_{tag}"
                prof.update(release=tag, release_date="")
            prof.update(name=name, species=species, slug=new_slug)
            dest = os.path.join(orgs, species, new_slug.split("/", 1)[1])
            if os.path.exists(dest):
                continue
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            if _mv(p, dest, done, log):
                slug_map[d] = prof
    # 3) the settings: profiles with no version folder (nothing downloaded yet)
    changed = bool(slug_map)
    for p in profs + ([cur] if cur else []):
        sl = p.get("slug", "")
        if sl in slug_map or "/" in sl:
            continue
        if not sl and int(p.get("taxid") or 0) == 9606:
            slug_map[sl] = dict(organisms.HUMAN, select="MANE Select")
        elif sl:
            sp = organisms.species_slug(p.get("name", ""))
            if p.get("source") == "custom":
                ns = f"{sp}/custom_{_safe(p.get('assembly_name', 'v'))}"
            else:
                ns = f"{sp}/{_safe(p.get('assembly_name', 'genome'))}_current"
            slug_map[sl] = dict(p, slug=ns, species=sp,
                                release=p.get("release") or ("current" if p.get("source")
                                                             != "custom" else
                                                             p.get("assembly_name", "")))
        changed = True
    if not changed:
        return

    def conv(p):
        if not isinstance(p, dict):
            return p
        sl = p.get("slug", "")
        if sl in slug_map and (sl or int(p.get("taxid") or 0) == 9606):
            np_ = dict(p, **{k: v for k, v in slug_map[sl].items()
                            if k in ("slug", "species", "release", "release_date", "source",
                                     "urls", "rna_db", "genome_db", "annotation")})
            return np_
        if "species" not in p and p.get("name"):
            return dict(p, species=organisms.species_slug(p["name"]))
        return p
    if profs:
        seen, lst = set(), []
        for p in map(conv, profs):
            if p.get("slug") not in seen:
                seen.add(p.get("slug"))
                lst.append(p)
        cfg["my_organisms"] = lst
    if cur:
        cfg["organism"] = conv(cur)
    elif "" in slug_map:                       # human was the default — point at its data
        cfg["organism"] = slug_map[""]
    if "" in slug_map and "/" in slug_map[""]["slug"] and \
            not slug_map[""]["slug"].endswith("_latest"):
        lst = cfg.setdefault("my_organisms", [])     # human's downloaded data — on the list
        if not any(p.get("slug") == slug_map[""]["slug"] for p in lst):
            lst.append(slug_map[""])
    if "" in slug_map:
        # the human data folder pointed at the main folder — now at its version folder
        dest = os.path.join(orgs, *slug_map[""]["slug"].split("/"))
        roots = {os.path.normcase(os.path.normpath(v)) for v in _variants(data)}

        def fix(v):
            if isinstance(v, str) and v and os.path.normcase(os.path.normpath(v)) in roots:
                return dest
            return v
        cfg["local_folder"] = fix(cfg.get("local_folder"))
        for v in (cfg.get("org_paths") or {}).values():
            if isinstance(v, dict):
                v["local_folder"] = fix(v.get("local_folder"))
    paths = cfg.get("org_paths")
    if isinstance(paths, dict):
        newp = {}
        for k, v in paths.items():
            key = "" if k == "Homo_sapiens" else k
            newp[slug_map[key]["slug"] if key in slug_map else k] = v
        cfg["org_paths"] = newp
    try:
        with open(settings_path, "w", encoding="utf-8") as fh:
            json.dump(cfg, fh, ensure_ascii=False, indent=2)
        log.append("organism data moved to version folders: "
                   + ", ".join(f"{k or 'human'} -> {v['slug']}" for k, v in slug_map.items()))
    except OSError as e:
        log.append(f"cannot update {settings_path}: {e}")


#: the settings of the "NCBI online" mode, removed in version 4.0.0
ONLINE_KEYS = ("source", "email", "api_key", "remember_api_key")


def _drop_online_mode(path: str, log: List[str]) -> bool:
    """Removes the traces of the "NCBI online" mode (version 4.0.0) from the
    settings. Returns True when the program was set to it — the window says so
    once."""
    if not path or not os.path.isfile(path):
        return False
    try:
        with open(path, encoding="utf-8") as fh:
            cfg = json.load(fh)
    except (OSError, ValueError):
        return False
    if not isinstance(cfg, dict) or not any(k in cfg for k in ONLINE_KEYS):
        return False
    was_online = cfg.get("source") == "online"
    for k in ONLINE_KEYS:
        cfg.pop(k, None)
    try:
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(cfg, fh, ensure_ascii=False, indent=2)
        log.append("removed the NCBI online mode from the settings"
                   + (" (it was selected)" if was_online else ""))
    except OSError as e:
        log.append(f"cannot update {path}: {e}")
        return False
    return was_online


def migrate(app_dir: str, settings_path: str = "") -> Dict[str, object]:
    """Renames the program's folders to English names and updates the settings.
    Returns the folders to use and a log of what was done."""
    done: List[Tuple[str, str]] = []
    log: List[str] = []
    _mv(os.path.join(app_dir, LEGACY_DATA_DIR), os.path.join(app_dir, DATA_DIR), done, log)
    _mv(os.path.join(app_dir, LEGACY_RESULTS_DIR), os.path.join(app_dir, RESULTS_DIR), done, log)
    data = pick(app_dir, DATA_DIR, LEGACY_DATA_DIR)
    results = pick(app_dir, RESULTS_DIR, LEGACY_RESULTS_DIR)
    _data_tree(data, done, log)
    if settings_path:
        _versions(data, settings_path, done, log)
    _projects(results, done, log)
    # a custom projects or data folder given in the settings
    try:
        with open(settings_path, encoding="utf-8") as fh:
            cfg = json.load(fh)
    except (OSError, ValueError, TypeError):
        cfg = {}
    if done:
        cfg = _rewrite(cfg, _pairs(done))
    out = cfg.get("outdir")
    if isinstance(out, str) and os.path.normpath(out) != os.path.normpath(results):
        _projects(out, done, log)
    _update_settings(settings_path, done, log)
    online = _drop_online_mode(settings_path, log)
    return {"data": data, "results": results, "log": log, "online_dropped": online}
