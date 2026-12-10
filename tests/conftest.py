# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""Settings shared by the tests: the path to the package and the typical reaction conditions."""

import os
import random
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("HF_I18N_DEBUG", "1")      # collecting the translation gaps


@pytest.fixture
def lab():
    """Reaction conditions as in the program's default master mix card."""
    return {"mg": 3.0, "primer_nm": 250.0, "dntp": 0.8, "mv": 50.0, "ta": 60.0}


@pytest.fixture
def lab_eng():
    """The same conditions under the names the oligo analyser uses."""
    return {"lab_mg": 3.0, "lab_primer_nm": 250.0, "lab_dntp": 0.8, "lab_mv": 50.0}


def _seq(n, gc, seed):
    r = random.Random(seed)
    return "".join(r.choice("CG") if r.random() < gc else r.choice("AT") for _ in range(n))


@pytest.fixture
def cpg_seq():
    """A stretch with a CpG island in the middle (for methylation and for island
    hunting).

    The edges are poor in CpG, the middle is rich — as in a real promoter;
    random DNA will not do for this test, because it is not CpG-depleted.
    """
    r = random.Random(11)
    edge = "".join(r.choice("ATATATATGC") for _ in range(400))
    core = "".join("CG" if r.random() < 0.34 else r.choice("CGAT") for _ in range(350))
    return edge + core + edge


@pytest.fixture
def plain_seq():
    """An ordinary stretch of DNA with moderate GC (Sanger, SNP, cloning)."""
    return _seq(1200, 0.48, 5)
