# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""The connection that READS a certificate must still speak a sound protocol.

`net.fetch_chain` opens a connection whose only purpose is to look at the
certificate the other side presents, so that the program can show it to the user
and ask whether to trust it. It therefore cannot verify that certificate — that
is what it is for.

The protocol version is a different matter. A bare `ssl.SSLContext` also offers
TLS 1.0 and 1.1, which are broken, and refusing them weakens nothing here. The
default differs between Python versions and builds, so the program says it
itself instead of relying on one (CodeQL py/insecure-protocol).
"""

import inspect
import ssl

from gyracore_primer.system import net


def test_the_certificate_reading_connection_refuses_tls_below_1_2():
    ctx = net.inspect_context()
    assert ctx.minimum_version >= ssl.TLSVersion.TLSv1_2, \
        f"it allows {ctx.minimum_version} — TLS 1.0 and 1.1 are broken"


def test_it_still_only_reads_the_certificate():
    """Pinning the protocol must not turn this into a verifying connection:
    then an intercepted connection would fail here instead of being shown to
    the user."""
    ctx = net.inspect_context()
    assert ctx.verify_mode == ssl.CERT_NONE and not ctx.check_hostname


def test_fetch_chain_uses_that_context():
    """So that a context built by hand cannot creep back in."""
    src = inspect.getsource(net.fetch_chain)
    assert "inspect_context()" in src
    assert "ssl.SSLContext(" not in src
