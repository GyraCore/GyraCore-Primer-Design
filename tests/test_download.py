# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""Downloading the reference data: the checksum and an abandoned part.

From the downloaded files the program builds the index and the BLAST databases,
and then designs primers on them. A file damaged while downloading, or appended
to an abandoned part, would silently give a wrong result — which is why the md5
sum (when the server publishes one) has to stop the download, and a part from
another download must not be used.

The tests set up an HTTP server of their own on localhost: they need no network.
"""

import functools
import hashlib
import http.server
import json
import os
import threading

import pytest

from gyracore_primer.data import datasets

CONTENT = b"ACGT" * 4096


@pytest.fixture
def http_server(tmp_path):
    """Serwer HTTP na katalogu tymczasowym; zwraca (adres bazowy, katalog)."""
    folder_ = tmp_path / "ftp"
    folder_.mkdir()
    handler = functools.partial(http.server.SimpleHTTPRequestHandler,
                                directory=str(folder_))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    datasets._MD5_DIR.clear()                 # the memory of the sums is global
    yield f"http://127.0.0.1:{srv.server_port}", folder_
    srv.shutdown()
    datasets._MD5_DIR.clear()


def _write_file(folder_, name_=b"dane.gz", content=CONTENT):
    (folder_ / name_.decode()).write_bytes(content)


def test_a_matching_md5_lets_the_file_through(http_server, tmp_path):
    base, folder_ = http_server
    _write_file(folder_)
    checksum = hashlib.md5(CONTENT).hexdigest()      # noqa: S324
    (folder_ / "md5checksums.txt").write_text(f"{checksum}  ./dane.gz\n", encoding="utf-8")
    dest = str(tmp_path / "out" / "dane.gz")
    assert datasets.download(f"{base}/dane.gz", dest) == dest
    assert open(dest, "rb").read() == CONTENT
    assert not os.path.exists(dest + ".part")
    assert not os.path.exists(dest + ".part.json")


def test_a_mismatching_md5_stops_and_deletes_the_file(http_server, tmp_path):
    base, folder_ = http_server
    _write_file(folder_)
    (folder_ / "md5checksums.txt").write_text("0" * 32 + "  ./dane.gz\n", encoding="utf-8")
    dest = str(tmp_path / "out" / "dane.gz")
    with pytest.raises(RuntimeError, match="suma kontrolna"):
        datasets.download(f"{base}/dane.gz", dest)
    assert not os.path.exists(dest), "plik o złej sumie nie może zostać"
    assert not os.path.exists(dest + ".part")


def test_a_missing_checksum_file_does_not_block_the_download(http_server, tmp_path):
    """Ensembl and the "GRCh38_latest" shortcut publish no md5 — the program
    promises no verification there, so the download has to succeed."""
    base, folder_ = http_server
    _write_file(folder_)
    dest = str(tmp_path / "out" / "dane.gz")
    assert datasets.download(f"{base}/dane.gz", dest) == dest
    assert open(dest, "rb").read() == CONTENT


def test_an_abandoned_part_from_another_url_is_discarded(http_server, tmp_path):
    base, folder_ = http_server
    _write_file(folder_)
    dest = str(tmp_path / "out" / "dane.gz")
    os.makedirs(os.path.dirname(dest))
    with open(dest + ".part", "wb") as fh:                    # fragment z innego pliku
        fh.write(b"STARE DANE")
    with open(dest + ".part.json", "w", encoding="utf-8") as fh:
        json.dump({"url": f"{base}/coinnego.gz", "done": 10}, fh)
    datasets.download(f"{base}/dane.gz", dest)
    assert open(dest, "rb").read() == CONTENT, "fragment z innego pobierania został dopisany"


def test_a_part_without_a_description_is_discarded(http_server, tmp_path):
    """A .part file from version <= 4.6.7 has no description — we do not know where it came from."""
    base, folder_ = http_server
    _write_file(folder_)
    dest = str(tmp_path / "out" / "dane.gz")
    os.makedirs(os.path.dirname(dest))
    with open(dest + ".part", "wb") as fh:
        fh.write(b"STARE DANE")
    datasets.download(f"{base}/dane.gz", dest)
    assert open(dest, "rb").read() == CONTENT


def test_resuming_the_same_download_appends(http_server, tmp_path):
    base, folder_ = http_server
    _write_file(folder_)
    dest = str(tmp_path / "out" / "dane.gz")
    os.makedirs(os.path.dirname(dest))
    half_ = len(CONTENT) // 2
    with open(dest + ".part", "wb") as fh:
        fh.write(CONTENT[:half_])
    with open(dest + ".part.json", "w", encoding="utf-8") as fh:
        json.dump({"url": f"{base}/dane.gz", "done": half_}, fh)
    datasets.download(f"{base}/dane.gz", dest)
    assert open(dest, "rb").read() == CONTENT, "wznowienie zepsuło plik"


def test_a_checksum_given_from_outside_takes_precedence(http_server, tmp_path):
    """blast.py knows the sum from a separate .md5 file — then we do not ask the directory."""
    base, folder_ = http_server
    _write_file(folder_)
    (folder_ / "md5checksums.txt").write_text("0" * 32 + "  ./dane.gz\n", encoding="utf-8")
    dest = str(tmp_path / "out" / "dane.gz")
    checksum = hashlib.md5(CONTENT).hexdigest()      # noqa: S324
    assert datasets.download(f"{base}/dane.gz", dest, md5=checksum) == dest
