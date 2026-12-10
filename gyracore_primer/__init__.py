# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""GyraCore Primer Design — the program package.

Layout:
    version, paths, i18n, report, methods   shared by the whole program
    gui/        the program window and its startup
    engine/     primer design, thermodynamics, melt curve
    assays/     assays: cloning, sequencing, SNP, methylation, dPCR...
    data/       organism data: downloads, index, projects, data record
    system/     environment, BLAST+, window-to-engine bridge, network

The package name is deliberately spelled out in full (not "gyracore") so that
programs of the GyraCore family do not take each other's namespace.
"""
from .version import APP_NAME, RELEASE_DATE, VERSION       # noqa: F401
