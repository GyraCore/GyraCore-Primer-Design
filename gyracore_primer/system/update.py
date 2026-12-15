# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""
gyracore_primer/system/update.py — checking for and installing a newer version
of the program.

The program is distributed as a copy of a git repository, so an update is
`git pull --ff-only` in the program folder. The check reads the version number
from the `version.py` file **of the branch the program came from** — the address
is built from the remote repository's address rather than hard-coded, so that a
copy from another repository does not ask about someone else's version.

The rules:
  * nothing happens by itself — the program asks and updates only after a yes;
  * `--ff-only`: when the folder holds local changes or the branches have
    diverged, the update stops and the program says what blocks it instead of
    overwriting anything;
  * a change in the first number of the version is a change in the methodology —
    the window has to say so, because results computed with the newer version
    may differ;
  * after an update the program has to be restarted: the running process holds
    the old code in memory.
"""

import json
import os
import re
import subprocess

from gyracore_primer.system import proc
import urllib.error
import urllib.request
from typing import Dict, List, Optional, Tuple

from gyracore_primer.i18n import L
from gyracore_primer.paths import ROOT
from gyracore_primer.version import VERSION

#: the program's repository — used when the copy does not come from git (e.g.
#: after installing from a package, where there is no address to read)
DEFAULT_REPO = "GyraCore/GyraCore-Primer-Design"
DEFAULT_RAW = f"https://raw.githubusercontent.com/{DEFAULT_REPO}/main"
UA = {"User-Agent": "GyraCore-PrimerDesign"}
TIMEOUT = 8.0
#: how many hours between checks at startup (a manual check always works)
EVERY_HOURS = 24


def parse_version(text: str) -> Tuple[int, ...]:
    """\"4.10.2\" → (4, 10, 2). Non-numeric parts (e.g. \"4.1.0rc1\") → the number
    alone."""
    out = []
    for part in str(text).strip().split("."):
        m = re.match(r"\d+", part)
        out.append(int(m.group(0)) if m else 0)
    return tuple(out + [0] * (3 - len(out)))[:3]


def newer(remote: str, local: str = VERSION) -> bool:
    """Whether `remote` is newer than `local` (compared part by part)."""
    return parse_version(remote) > parse_version(local)


def methodology_change(remote: str, local: str = VERSION) -> bool:
    """Whether the first number of the version changes — i.e. the methodology (see
    CHANGELOG)."""
    return parse_version(remote)[0] > parse_version(local)[0]


# ── where this copy of the program came from ────────────────────────────────
def _git(*args: str, cwd: str = "") -> Tuple[int, str]:
    try:
        r = proc.run(["git", "-C", cwd or ROOT, *args], capture_output=True,
                           text=True, timeout=30)
        return r.returncode, (r.stdout + r.stderr).strip()
    except (OSError, subprocess.SubprocessError) as e:
        return 127, f"{type(e).__name__}: {e}"


def is_git_copy() -> bool:
    """Whether the program folder is a repository copy (only such a copy can be
    updated)."""
    code, out = _git("rev-parse", "--is-inside-work-tree")
    return code == 0 and out.strip() == "true"


def origin() -> Dict[str, str]:
    """The address and branch of this copy: {'url', 'owner', 'repo', 'branch',
    'raw'}. An empty dict when this is not a copy of a git repository from
    GitHub."""
    if not is_git_copy():
        return {}
    code, url = _git("remote", "get-url", "origin")
    if code != 0 or not url:
        return {}
    m = re.search(r"github\.com[:/]+([^/]+)/([^/\s]+?)(?:\.git)?$", url.strip())
    if not m:
        return {}
    code, branch = _git("rev-parse", "--abbrev-ref", "HEAD")
    branch = branch.strip() if code == 0 and branch.strip() != "HEAD" else "main"
    owner, repo = m.group(1), m.group(2)
    return {"url": url.strip(), "owner": owner, "repo": repo, "branch": branch,
            "raw": f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}"}


def repo_slug() -> str:
    """The \"owner/repository\" of this copy of the program."""
    src = origin()
    return f"{src['owner']}/{src['repo']}" if src else DEFAULT_REPO


def releases_url() -> str:
    """Strona z gotowymi plikami do pobrania (instalator, AppImage)."""
    return f"https://github.com/{repo_slug()}/releases/latest"


def can_pull() -> bool:
    """Whether this copy can be updated in place (git) or a new installer has to
    be downloaded. A copy installed from a package has no repository."""
    from gyracore_primer import paths
    return not paths.FROZEN and is_git_copy()


def _get(url: str, timeout: float = TIMEOUT) -> str:
    rq = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(rq, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


# ── sprawdzenie ──────────────────────────────────────────────────────────────
def check(timeout: float = TIMEOUT) -> Dict[str, object]:
    """Asks the server for the version number. Returns:
    {'ok', 'version', 'newer', 'methodology', 'notes', 'where', 'error'}.
    It never raises — no network simply means ok=False."""
    src = origin()
    base = src.get("raw") or DEFAULT_RAW
    out: Dict[str, object] = {"ok": False, "version": "", "newer": False,
                              "methodology": False, "notes": "", "where": base,
                              "error": "", "can_pull": can_pull(),
                              "page": releases_url(), "blocked": []}
    try:
        txt = _get(f"{base}/gyracore_primer/version.py", timeout)
    except (urllib.error.URLError, OSError, ValueError) as e:
        out["error"] = _why(e)
        return out
    m = re.search(r'^VERSION\s*=\s*["\']([^"\']+)["\']', txt, re.M)
    if not m:
        out["error"] = L("serwer nie podał numeru wersji",
                         "the server gave no version number")
        return out
    ver = m.group(1)
    out.update(ok=True, version=ver, newer=newer(ver), methodology=methodology_change(ver))
    if out["newer"] and out["can_pull"]:
        # co stoi na przeszkodzie, wiadomo ZANIM program cokolwiek zaproponuje
        out["blocked"] = blockers()
    if out["newer"]:
        try:
            out["notes"] = changelog_entry(_get(f"{base}/CHANGELOG.md", timeout), ver)
        except (urllib.error.URLError, OSError, ValueError):
            out["notes"] = ""
    return out


def _why(e: Exception) -> str:
    code = getattr(e, "code", None)
    if code == 404:
        return L("nie znaleziono pliku wersji w repozytorium",
                 "the version file was not found in the repository")
    reason = getattr(e, "reason", None)
    return str(reason or e) or type(e).__name__


def changelog_entry(md: str, version: str) -> str:
    """The piece of the changelog for one version (without the header with the
    number)."""
    lines, keep, out = md.splitlines(), False, []
    for line in lines:
        if line.startswith("## "):
            if keep:
                break
            keep = line[3:].strip().startswith(version)
            continue
        if keep:
            out.append(line)
    return "\n".join(out).strip()


# ── aktualizacja ─────────────────────────────────────────────────────────────
def blockers() -> List[str]:
    """What stands in the way of an update (an empty list = it can go ahead)."""
    if not is_git_copy():
        return [L("Folder programu nie jest kopią repozytorium git — pobierz nową wersję "
                  "ręcznie ze strony projektu.",
                  "The program folder is not a git copy — download the new version "
                  "manually from the project page.")]
    code, _out = _git("--version")
    if code != 0:
        return [L("Nie znaleziono programu git.", "The git program was not found.")]
    out = []
    code, dirty = _git("status", "--porcelain", "--untracked-files=no")
    if code == 0 and dirty.strip():
        files = ", ".join(sorted({x[3:] for x in dirty.splitlines()})[:5])
        out.append(L(f"W folderze programu są własne zmiany ({files}) — zapisz je albo "
                     "cofnij, zanim zaktualizujesz.",
                     f"There are local changes in the program folder ({files}) — save or "
                     "revert them before updating."))
    if not origin():
        out.append(L("Ta kopia nie ma adresu repozytorium (origin).",
                     "This copy has no repository address (origin)."))
    return out


def pull() -> Tuple[bool, str]:
    """`git pull --ff-only`. Returns (succeeded, a description for the user)."""
    stop = blockers()
    if stop:
        return False, " ".join(stop)
    code, out = _git("pull", "--ff-only")
    if code != 0:
        return False, out or L("git pull nie powiódł się", "git pull failed")
    return True, out or L("gotowe", "done")


def installed_version() -> str:
    """The version number from the file on disk — after an update, without a
    restart (the module in memory still holds the old value)."""
    try:
        with open(os.path.join(ROOT, "gyracore_primer", "version.py"),
                  encoding="utf-8") as fh:
            m = re.search(r'^VERSION\s*=\s*["\']([^"\']+)["\']', fh.read(), re.M)
        return m.group(1) if m else VERSION
    except OSError:
        return VERSION


# ── when to check ───────────────────────────────────────────────────────────
def due(cfg: Optional[dict], now: Optional[float] = None) -> bool:
    """Whether it is time to check at startup: when it is enabled and EVERY_HOURS
    have passed."""
    import time
    cfg = cfg or {}
    if not cfg.get("check_updates", True):
        return False
    last = cfg.get("update_checked_at")
    try:
        last = float(last)
    except (TypeError, ValueError):
        return True
    return ((now if now is not None else time.time()) - last) >= EVERY_HOURS * 3600


def mark_checked(cfg: dict, now: Optional[float] = None) -> None:
    import time
    cfg["update_checked_at"] = float(now if now is not None else time.time())


def skip(cfg: dict, version: str) -> None:
    """Remembers the version the user does not want to hear about again."""
    cfg["update_skip"] = str(version)


def skipped(cfg: Optional[dict], version: str) -> bool:
    return bool((cfg or {}).get("update_skip")) and (cfg or {})["update_skip"] == version


def json_summary() -> str:
    """For the log: where we check and what (no user data)."""
    src = origin()
    return json.dumps({"version": VERSION, "origin": src.get("url", ""),
                       "branch": src.get("branch", "")}, ensure_ascii=False)
