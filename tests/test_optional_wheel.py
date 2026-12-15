# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""An optional package for the copy installed from a package.

ViennaRNA does not travel inside the .exe / AppImage: its licence forbids
passing IT on for a fee, while the GPL grants everyone the right to pass THIS
program on for a fee. That is about distributing it - it says nothing against
the user fetching it from its own index onto their own computer, which is
exactly what happens when the program is installed from source.

The installed copy has its own Python and no pip, so until now it only had a
note saying "run the program from source". It now has a button: the program
downloads the wheel built for exactly its own Python, checks the checksum from
the index and unpacks it into the user's folder.

The checks that reach the network are skipped unless GYRACORE_NET_TESTS=1.
"""

import os

import pytest

from gyracore_primer.system import env, pypkg

NET = pytest.mark.skipif(not os.environ.get("GYRACORE_NET_TESTS"),
                         reason="nie rusza sieci (GYRACORE_NET_TESTS=1 włącza)")


def test_the_installed_copy_gets_a_button_for_viennarna(monkeypatch):
    """Frozen, with ViennaRNA absent: a fix that can be carried out, not a note
    to read. It is installed in the test environment, so it is hidden on
    purpose — otherwise the check would have nothing to report."""
    monkeypatch.setattr(env, "FROZEN", True)
    real = env._module_ok
    monkeypatch.setattr(env, "_module_ok",
                        lambda mod: (False, "ModuleNotFoundError: No module named 'RNA'")
                        if mod == "RNA" else real(mod))
    checks = env.run_checks({}, env.platform_info({}))
    rna = [c for c in checks if c.key == "py:ViennaRNA"]
    assert rna, "ViennaRNA is not among the checks"
    c = rna[0]
    assert not c.ok
    assert c.fix is not None and c.fix.kind == "wheel", \
        f"the fix is {c.fix and c.fix.kind!r} - the window draws no button for that"
    assert c.fix.packages == ["ViennaRNA"]
    assert not c.required, "it is optional - it must not block anything"


def test_the_window_draws_a_button_for_that_kind():
    """The three kinds the row shows a button for."""
    import io
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    src = io.open(os.path.join(here, "gyracore_primer", "gui", "app.py"),
                  encoding="utf-8").read()
    assert 'c.fix.kind in ("pip", "apt", "wheel")' in src
    assert '("pip", "apt", "wheel", "blast")' in src       # "install everything missing"


def test_a_package_with_no_wheel_for_this_python_is_refused(monkeypatch):
    """Better a clear message than a package that will not import."""
    monkeypatch.setattr(pypkg, "_tags", lambda: ("cp99", ["win_amd64"]))
    monkeypatch.setattr(pypkg.urllib.request, "urlopen",
                        lambda *a, **k: _FakeIndex())
    with pytest.raises(RuntimeError) as e:
        pypkg.choose("ViennaRNA")
    assert "cp99" in str(e.value)


class _FakeIndex:
    DATA = ('{"info": {"version": "2.8.0"}, "urls": [{"filename": '
            '"viennarna-2.8.0-cp313-cp313-win_amd64.whl", "url": '
            '"https://files.pythonhosted.org/x.whl", "digests": {"sha256": "ab"}, '
            '"size": 1}]}')

    def read(self, *_a):
        return self.DATA.encode()

    def __enter__(self):
        return self

    def __exit__(self, *_a):
        return False


def test_a_file_from_anywhere_but_the_index_is_refused(monkeypatch):
    """The wheel is taken only from the host the index serves them from."""
    monkeypatch.setattr(pypkg, "_tags", lambda: ("cp313", ["win_amd64"]))

    class Elsewhere(_FakeIndex):
        DATA = _FakeIndex.DATA.replace("files.pythonhosted.org", "example.com")

    monkeypatch.setattr(pypkg.urllib.request, "urlopen", lambda *a, **k: Elsewhere())
    with pytest.raises(RuntimeError):
        pypkg.choose("ViennaRNA")


@NET
def test_the_index_has_a_wheel_for_this_python():
    w = pypkg.choose("ViennaRNA")
    assert w["sha256"] and w["url"].startswith("https://files.pythonhosted.org/")
    assert f"cp{__import__('sys').version_info.major}" in w["filename"]


@NET
def test_it_downloads_unpacks_and_computes(tmp_path, monkeypatch):
    monkeypatch.setattr(pypkg, "TARGET", str(tmp_path / "packages"))
    stages = []
    ver = pypkg.install("ViennaRNA", lambda m, f: stages.append(m))
    assert ver and pypkg.installed("RNA")
    import RNA
    structure, energy = RNA.fold_compound("GGGAAACCCUUUGGGAAACCCUUU").mfe()
    assert structure.count("(") > 3 and energy < 0
    assert stages and "gotowe" in stages[-1]
