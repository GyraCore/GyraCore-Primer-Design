# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""Downloading the BLAST+ package from the NCBI server: the checksum is mandatory.

The README and the installation description promise that the md5 sum is checked.
A package with no confirmed sum must not be unpacked — neither silently (the
promise would then be false) nor with a mere message in the progress bar, which
nobody reads.
"""

import io
import os
import tarfile

import pytest

from gyracore_primer.system import blast


def _pack(path: str) -> None:
    """A minimal .tar.gz package with a file inside (the content does not matter)."""
    with tarfile.open(path, "w:gz") as tf:
        data = b"nie-blast"
        info = tarfile.TarInfo("ncbi-blast-0.0.0+/bin/blastn")
        info.size = len(data)
        tf.addfile(info, io.BytesIO(data))


@pytest.fixture
def download_(tmp_path, monkeypatch):
    """Replaces the network: `latest_archive` and the package download."""
    name = "ncbi-blast-0.0.0+-x64-linux.tar.gz"
    monkeypatch.setattr(blast, "latest_archive",
                        lambda *a, **k: (name, "https://example.invalid/" + name,
                                         "https://example.invalid/" + name + ".md5"))
    from gyracore_primer.data import datasets
    monkeypatch.setattr(datasets, "download",
                        lambda url, dest, cb=None, cancel=None, md5="", verify=True:
                        (_pack(dest), dest)[1])
    return str(tmp_path / "blast"), name


def test_a_missing_checksum_stops_the_installation(download_, monkeypatch):
    dest, name = download_

    def boom_(*a, **k):
        raise OSError("serwer nie odpowiada")

    monkeypatch.setattr(blast.urllib.request, "urlopen", boom_)
    monkeypatch.setattr(blast.time, "sleep", lambda s: None)
    with pytest.raises(RuntimeError, match="sumy kontrolnej"):
        blast.install(dest=dest)
    assert not os.path.exists(os.path.join(dest, name)), "paczka bez sumy ma zostać usunięta"
    assert not os.path.isdir(os.path.join(dest, "ncbi-blast-0.0.0+"))


def test_a_wrong_checksum_stops_the_installation(download_, monkeypatch):
    dest, name = download_

    class _R:
        def read(self):
            return b"0" * 32 + b"  " + name.encode()

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    monkeypatch.setattr(blast.urllib.request, "urlopen", lambda *a, **k: _R())
    with pytest.raises(RuntimeError, match="suma kontrolna"):
        blast.install(dest=dest)
    assert not os.path.exists(os.path.join(dest, name))
