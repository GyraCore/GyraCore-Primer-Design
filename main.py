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

from gyracore_primer.gui.starter import main

if __name__ == "__main__":
    sys.exit(main())
