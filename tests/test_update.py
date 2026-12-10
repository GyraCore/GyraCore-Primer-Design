# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""Checking for and installing a newer version of the program.

An update in a scientific program has to be predictable: nothing happens by
itself, nobody's changes are overwritten, and a change of the methodology (the
first number of the version) has to be recognized, because it changes the
results.
"""

import json

import pytest

from gyracore_primer.system import update as u
from gyracore_primer.version import VERSION


# ── comparing version numbers ───────────────────────────────────────────────
@pytest.mark.parametrize("a, b, expected", [
    ("4.3.0", "4.2.9", True), ("4.2.9", "4.3.0", False), ("4.2.2", "4.2.2", False),
    ("10.0.0", "9.9.9", True), ("4.10.0", "4.9.0", True), ("5.0.0", "4.99.99", True),
])
def test_a_newer_version(a, b, expected):
    """“4.10” is more than “4.9” — a text comparison would say the opposite."""
    assert u.newer(a, b) is expected


def test_a_methodology_change_is_the_first_number():
    assert u.methodology_change("5.0.0", "4.9.9") is True
    assert u.methodology_change("4.9.9", "4.2.0") is False


def test_a_version_number_with_a_suffix_does_not_break_the_comparison():
    assert u.parse_version("4.3.0rc1") == (4, 3, 0)
    assert u.newer("4.3.0rc1", "4.2.0") is True


# ── czytanie historii zmian ─────────────────────────────────────────────────
#: a made-up number — it must not collide with the real version of the program after a bump
NEWER = "999.1.0"
HIST = f"""# Historia zmian

## {NEWER} — 2026-12-09
**Nowa rzecz.**

- punkt pierwszy
- punkt drugi

## 4.2.2 — 2026-12-08
Stare.
"""


def test_from_the_changelog_we_take_only_the_entry_of_that_version():
    e = u.changelog_entry(HIST, NEWER)
    assert "punkt pierwszy" in e and "Stare." not in e and "Historia zmian" not in e


def test_a_missing_entry_is_empty_text_and_not_an_error():
    assert u.changelog_entry(HIST, "9.9.9") == ""


# ── when to check ───────────────────────────────────────────────────────────
def test_a_disabled_check_does_not_ask_the_server():
    assert u.due({"check_updates": False}) is False


def test_the_first_run_checks():
    assert u.due({}) is True


def test_the_second_check_comes_only_after_a_day():
    cfg = {}
    u.mark_checked(cfg, now=1000.0)
    assert u.due(cfg, now=1000.0 + 3600) is False
    assert u.due(cfg, now=1000.0 + u.EVERY_HOURS * 3600 + 1) is True


def test_a_skipped_version_does_not_come_back():
    cfg = {}
    u.skip(cfg, NEWER)
    assert u.skipped(cfg, NEWER) is True
    assert u.skipped(cfg, "4.4.0") is False


# ── the safety of the update ────────────────────────────────────────────────
def test_a_dirty_folder_blocks_the_update(monkeypatch):
    """One's own changes in the program folder must not be overwritten."""
    monkeypatch.setattr(u, "is_git_copy", lambda: True)
    monkeypatch.setattr(u, "origin", lambda: {"owner": "x", "repo": "y", "branch": "main"})
    monkeypatch.setattr(u, "_git", lambda *a, **k: (0, " M gyracore_primer/version.py"))
    stop = u.blockers()
    assert stop and "version.py" in stop[0]


def test_without_a_git_repository_there_is_no_updating(monkeypatch):
    monkeypatch.setattr(u, "is_git_copy", lambda: False)
    stop = u.blockers()
    assert stop and "git" in stop[0]


def test_pull_does_not_run_when_something_blocks_it(monkeypatch):
    monkeypatch.setattr(u, "blockers", lambda: ["powód"])
    called = []
    monkeypatch.setattr(u, "_git", lambda *a, **k: called.append(a) or (0, ""))
    ok, msg = u.pull()
    assert ok is False and msg == "powód" and not called, "nie wolno wołać git pull"


def test_pull_uses_ff_only(monkeypatch):
    """`--ff-only`: the update may fail, but it will not do a merge."""
    monkeypatch.setattr(u, "blockers", lambda: [])
    called = []
    monkeypatch.setattr(u, "_git", lambda *a, **k: (called.append(a), (0, "Updating"))[1])
    ok, _msg = u.pull()
    assert ok is True and called == [("pull", "--ff-only")]


# ── sprawdzenie bez sieci ───────────────────────────────────────────────────
def test_no_network_is_not_an_exception(monkeypatch):
    def boom(_url, _t=0):
        raise OSError("brak sieci")
    monkeypatch.setattr(u, "_get", boom)
    r = u.check()
    assert r["ok"] is False and r["error"] and r["newer"] is False


def test_check_reads_the_version_number_and_the_changelog(monkeypatch):
    def fake(url, _t=0):
        return f'VERSION = "{NEWER}"\n' if url.endswith("version.py") else HIST
    monkeypatch.setattr(u, "_get", fake)
    r = u.check()
    assert r["ok"] and r["version"] == NEWER and r["newer"] is True
    assert "punkt pierwszy" in r["notes"]


def test_check_does_not_offer_an_older_version(monkeypatch):
    monkeypatch.setattr(u, "_get", lambda url, _t=0: 'VERSION = "0.1.0"\n')
    r = u.check()
    assert r["ok"] is True and r["newer"] is False


def test_the_check_url_comes_from_the_repository_of_this_copy(monkeypatch):
    """A copy from someone's fork asks for their version, not the original's."""
    monkeypatch.setattr(u, "origin", lambda: {
        "owner": "ktos", "repo": "moj-fork", "branch": "main",
        "raw": "https://raw.githubusercontent.com/ktos/moj-fork/main"})
    seen_ = []
    monkeypatch.setattr(u, "_get", lambda url, _t=0: seen_.append(url) or 'VERSION = "1.0.0"')
    u.check()
    assert seen_ and seen_[0].startswith("https://raw.githubusercontent.com/ktos/moj-fork/main")


def test_the_source_description_contains_no_user_data():
    d = json.loads(u.json_summary())
    assert set(d) == {"version", "origin", "branch"} and d["version"] == VERSION


# ── wersja zainstalowana z pakietu (bez repozytorium git) ───────────────────
def test_an_installed_copy_does_not_update_itself_with_git(monkeypatch):
    """After an installation from the .exe/AppImage there is no repository — a new
    version is downloaded from the releases page, and the program has to know that
    before it proposes anything."""
    from gyracore_primer import paths
    monkeypatch.setattr(paths, "FROZEN", True)
    assert u.can_pull() is False


def test_a_git_copy_updates_itself_in_place(monkeypatch):
    from gyracore_primer import paths
    monkeypatch.setattr(paths, "FROZEN", False)
    monkeypatch.setattr(u, "is_git_copy", lambda: True)
    assert u.can_pull() is True


def test_the_releases_page_points_to_the_repository_of_this_copy(monkeypatch):
    monkeypatch.setattr(u, "origin", lambda: {"owner": "ktos", "repo": "fork",
                                              "branch": "main", "raw": "x"})
    assert u.releases_url() == "https://github.com/ktos/fork/releases/latest"
    monkeypatch.setattr(u, "origin", lambda: {})
    assert u.DEFAULT_REPO in u.releases_url()


def test_check_says_which_way_the_update_goes(monkeypatch):
    monkeypatch.setattr(u, "_get", lambda url, _t=0: f'VERSION = "{NEWER}"\n')
    monkeypatch.setattr(u, "can_pull", lambda: False)
    r = u.check()
    assert r["can_pull"] is False and r["page"].endswith("/releases/latest")
