# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""
gyracore_primer/data/runs.py — named result sets of the standalone tools.

Some tools need no project: methylation, the oligo analyzer and dPCR compute
from whatever you paste, and cloning and SNP genotyping do too when you give a
sequence instead of a gene symbol. Such analyses get their own named sets next
to the projects:

    results/
      GAPDH expression/       a project (project.json, genes, tools/...)
      methylation/
        Test/                 a set named "Test"
          methyl-...gcres.json  the analyses of that set
      oligo/  cloning/  sanger/  snp/  dpcr/

The name is optional — an empty field gives a name made of the date, so that
"paste and compute" does not start with inventing a name. The tool folder names
are English (see CLAUDE.md) and reserved: a project cannot take one of them,
because it would land in the same place. In the program window these folders are
called "sets"; in the code they stayed "runs", which is what this module is
named after.
"""

import datetime
import json
import os
import re
from typing import Dict, List, Optional

#: tool -> folder of its sets (inside a project the analyses live in
#: tools/<tool>/,
#: here the names are fuller, because these folders are visible to the user)
TOOL_DIRS: Dict[str, str] = {
    "oligo": "oligo",
    "cloning": "cloning",
    "sanger": "sanger",
    "snp": "snp",
    "methyl": "methylation",
    "dpcr": "dpcr",
}

#: tools that work without a project (primer design requires one)
STANDALONE = tuple(TOOL_DIRS)


def reserved_names() -> List[str]:
    """Names a project cannot take — the tool folders occupy them."""
    return sorted(TOOL_DIRS.values())


def is_reserved(name: str) -> bool:
    return (name or "").strip().lower() in {n.lower() for n in reserved_names()}


#: folder name used when nothing is left of the given name (the rule: folders
#: created by the program have English names — see CLAUDE.md and data/migrate.py)
UNNAMED = "unnamed"


def safe_name(name: str) -> str:
    """The set name as a folder name (without characters Windows forbids)."""
    out = re.sub(r"[^\w .\-+()\[\]]+", "_", (name or "").strip(), flags=re.UNICODE)
    out = out.strip(" .")[:80]
    return out or UNNAMED


def default_name(when: Optional[datetime.datetime] = None) -> str:
    """A name for an empty field: just the date, so computing needs no naming."""
    return (when or datetime.datetime.now()).strftime("%Y-%m-%d_%H%M")


def tool_dir(base: str, tool: str) -> str:
    """The folder holding all sets of a tool (results/methylation/)."""
    return os.path.join(base, TOOL_DIRS.get(tool, tool or "tool"))


def run_dir(base: str, tool: str, name: str = "") -> str:
    """Folder jednego nazwanego zestawu (results/methylation/Test/)."""
    return os.path.join(tool_dir(base, tool), safe_name(name or default_name()))


def create(base: str, tool: str, name: str = "") -> str:
    """Creates the set folder and returns its path (an existing one is kept)."""
    path = run_dir(base, tool, name)
    os.makedirs(path, exist_ok=True)
    return path


def _stamp(path: str) -> str:
    try:
        return datetime.datetime.fromtimestamp(
            os.path.getmtime(path)).strftime("%Y-%m-%d %H:%M")
    except OSError:
        return ""


def list_runs(base: str, tool: str) -> List[dict]:
    """A tool's sets, newest first: name, folder, how many analyses, when."""
    from gyracore_primer.assays import results as R
    root = tool_dir(base, tool)
    out: List[dict] = []
    try:
        names = os.listdir(root)
    except OSError:
        return out
    for name in names:
        d = os.path.join(root, name)
        if not os.path.isdir(d):
            continue
        try:
            files = [f for f in os.listdir(d) if f.endswith(R.EXT)]
        except OSError:
            files = []
        out.append({"name": name, "dir": d, "n": len(files), "updated": _stamp(d)})
    out.sort(key=lambda x: (x["updated"], x["name"]), reverse=True)
    return out


def analyses(base: str, tool: str, name: str) -> List[dict]:
    """The analyses of one set (described as in the project preview)."""
    from gyracore_primer.assays import results as R
    return R.listing(run_dir(base, tool, name))


def n_analyses(base: str, tool: str) -> int:
    """How many analyses a tool has across all of its sets."""
    return sum(r["n"] for r in list_runs(base, tool))


def delete_run(path: str) -> List[str]:
    """Deletes the set folder; returns the files that could not be removed."""
    left: List[str] = []
    for folder, _dirs, files in os.walk(path, topdown=False):
        for f in files:
            full = os.path.join(folder, f)
            try:
                os.remove(full)
            except OSError:
                left.append(full)
        try:
            os.rmdir(folder)
        except OSError:
            pass
    return left


# ══════════════════════════════════════════════════════════════════════════════
#  LINK TO A PROJECT
# ══════════════════════════════════════════════════════════════════════════════
#: opis zestawu obok jego analiz
META = "run.json"


def _meta_path(path: str) -> str:
    return os.path.join(path, META)


def meta(path: str) -> dict:
    """The set description (run.json), or an empty dict when there is none."""
    try:
        with open(_meta_path(path), encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def write_meta(path: str, data: dict) -> str:
    """Writes the set description through a temporary file (an interruption
    halfway through leaves no damaged file)."""
    os.makedirs(path, exist_ok=True)
    full = _meta_path(path)
    tmp = full + ".part"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
    os.replace(tmp, full)
    return full


def project_ref(meta_or_project: Optional[dict]) -> dict:
    """A reference to a project: its name and creation date.

    The creation date never changes inside a project, so it identifies the
    project even after the folder is renamed — and it stays true once the
    project is gone.
    """
    p = meta_or_project or {}
    name = (p.get("name") or "").strip()
    if not name:
        return {}
    return {"name": name, "created": p.get("created", "")}


def set_project(base: str, tool: str, name: str, project: Optional[dict]) -> dict:
    """Writes (or clears) the link between a set and a project.

    The project knows nothing about it: it is the set that remembers what it was
    about. That way deleting a project does not take the analyses with it, and
    the analyses do not clutter the project.
    """
    path = create(base, tool, name)
    data = meta(path)
    ref = project_ref(project)
    if ref:
        data["project"] = ref
    else:
        data.pop("project", None)
    data["tool"] = tool
    data["name"] = safe_name(name or default_name())
    data["updated"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    write_meta(path, data)
    return ref


def set_data(base: str, tool: str, name: str, data: Optional[dict]) -> dict:
    """Records in the set description which reference data it was computed on.

    A set does not belong to a project, so there is nowhere to recover this
    from — and without it the set report cannot say what the result came from.
    """
    path = create(base, tool, name)
    meta_ = meta(path)
    if data:
        meta_["data"] = dict(data)
    else:
        meta_.pop("data", None)
    meta_["tool"] = tool
    meta_["updated"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    write_meta(path, meta_)
    return dict(data or {})


def data_of(base: str, tool: str, name: str) -> dict:
    """The reference data recorded with this set (or an empty dict)."""
    if not name:
        return {}
    return dict(meta(run_dir(base, tool, name)).get("data") or {})


def project_of(base: str, tool: str, name: str) -> dict:
    """The project this set belongs to (or an empty dict)."""
    if not name:
        return {}
    return project_ref(meta(run_dir(base, tool, name)).get("project"))


def same_project(a: Optional[dict], b: Optional[dict]) -> bool:
    """Whether two references point at the same project.

    Both the name and the creation date must match. The date alone is not
    enough, because it has one-minute resolution — two projects created in the
    same minute would look like one. The name alone is not enough either,
    because a project deleted and created again under the same name is a
    different project. The program never renames a project, and the name in
    project.json survives a folder renamed by hand.
    """
    a, b = a or {}, b or {}
    if not a or not b:
        return False
    if (a.get("name") or "").strip() != (b.get("name") or "").strip():
        return False
    if a.get("created") and b.get("created"):
        return a["created"] == b["created"]
    return True


def for_project(base: str, project: Optional[dict]) -> List[dict]:
    """Sets linked to this project — from every tool, newest first.

    The project does not keep them, so we find them by reading the set
    descriptions. There are as many files as sets, and each has a few lines.
    """
    ref = project_ref(project)
    out: List[dict] = []
    if not ref:
        return out
    for tool in STANDALONE:
        for r in list_runs(base, tool):
            if same_project(meta(r["dir"]).get("project"), ref):
                out.append(dict(r, tool=tool))
    out.sort(key=lambda x: (x["updated"], x["name"]), reverse=True)
    return out
