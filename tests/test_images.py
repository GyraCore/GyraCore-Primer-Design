# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""The program opens only its own pictures, and never computes on their pixels.

A Pillow advisory (ImageMath: INT32_MIN divided or taken modulo by -1 overflows
and the process dies with SIGFPE) has no patched version to install. It needs
two things to bite: a picture from an untrusted source, and ImageMath doing
arithmetic on its pixels. This program does neither — every image it opens is
one of its own PNG icons, shipped inside the package, and it never does
arithmetic on pixels at all.

That was true when the advisory arrived. These checks are what keep it true:
the day somebody opens a picture chosen by the user, or reaches for ImageMath,
this fails and the advisory has to be weighed again.
"""

import io
import os
import re

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _python_sources():
    for root, dirs, files in os.walk(os.path.join(HERE, "gyracore_primer")):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for name in files:
            if name.endswith(".py"):
                path = os.path.join(root, name)
                yield path, io.open(path, encoding="utf-8").read()


def test_the_program_never_computes_on_pixels():
    """ImageMath is where the advisory lives."""
    guilty = [os.path.relpath(p, HERE) for p, src in _python_sources()
              if re.search(r"\bImageMath\b", src)]
    assert not guilty, f"ImageMath appears in: {guilty}"


def test_every_picture_opened_is_one_of_the_program_s_own():
    """A picture chosen by the user would be the other half of the advisory."""
    bad = []
    for path, src in _python_sources():
        for m in re.finditer(r"Image\.open\(([^\n]*)", src):
            call = m.group(1)
            if not re.search(r"\bASSETS\b|paths\.asset\(", call):
                line = src[:m.start()].count("\n") + 1
                bad.append(f"{os.path.relpath(path, HERE)}:{line}: {call.strip()[:60]}")
    assert not bad, ("a picture is opened from somewhere other than the program's own "
                     "assets:\n  " + "\n  ".join(bad))
