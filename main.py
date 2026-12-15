#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""
GyraCore Primer Design — started the same way as the rest of GyraCore:

    py main.py              (Windows, PowerShell)
    python3 main.py         (Linux)

The program computes on the system it is installed on. The computing parts
(Primer3, BLAST+, ViennaRNA) do not have to be hunted down by hand — the program
downloads what is missing itself, without administrator rights.
"""
import sys

if __name__ == "__main__":
    # The optional packages the user added themselves (the copy installed from a
    # package has its own Python and no pip, so they live in the user's folder).
    # This has to happen before anything imports them - see system/pypkg.py.
    from gyracore_primer.system import pypkg
    pypkg.enable()
    if "--self-test" in sys.argv:
        # Checks that the built package carries everything the program computes
        # with, and opens no window - the release build runs this on what it has
        # just built. See gyracore_primer/system/selftest.py for why.
        #
        # An optional path after the flag gets a copy of the report. The .exe is
        # built windowed, so on Windows nothing it prints reaches the console
        # that started it; the file is the only way to see what failed.
        from gyracore_primer.system.selftest import run
        i = sys.argv.index("--self-test")
        where = sys.argv[i + 1] if len(sys.argv) > i + 1 else ""
        code = run()
        if where:
            import io as _io
            buf = _io.StringIO()
            run(buf)
            with open(where, "w", encoding="utf-8") as fh:
                fh.write(buf.getvalue())
        sys.exit(code)
    from gyracore_primer.gui.starter import main
    sys.exit(main())
