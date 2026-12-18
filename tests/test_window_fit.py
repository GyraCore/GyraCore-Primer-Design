# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore
"""The pop-up windows: the middle of the screen and fitting into the work area.

A dialog window larger than the screen goes under the taskbar and cannot be
closed with the mouse — on a 1366 x 768 laptop this concerned the "My organisms"
window (1040 x 660 with a smallest size of 900 x 560). The size is now computed by
`fit_box`, which clips the window to the work area of the monitor and places it in
the middle.

The test needs tkinter and a screen, so without them it is skipped.
"""

import os
import sys

import pytest

tkinter = pytest.importorskip("tkinter")
if sys.platform.startswith("linux") and not os.environ.get("DISPLAY"):
    pytest.skip("brak ekranu (DISPLAY)", allow_module_level=True)
pytest.importorskip("customtkinter")


@pytest.fixture(scope="module")
def A():
    from gyracore_primer.gui import app as mod
    return mod


@pytest.fixture(scope="module")
def root(A):
    import customtkinter as ctk
    r = ctk.CTk()
    r.withdraw()
    r.update()
    yield r
    try:
        r.destroy()
    except tkinter.TclError:
        pass


def _work(A, root):
    return A.work_area(root)


def test_the_work_area_is_sensible(A, root):
    l, t, r, b = _work(A, root)
    assert r - l >= 320 and b - t >= 240
    assert r <= root.winfo_screenwidth() + 1
    assert b <= root.winfo_screenheight() + 1


def test_a_window_larger_than_the_screen_is_clipped(A, root):
    l, t, r, b = _work(A, root)
    x, y, w, h = A.fit_box(root, (r - l) * 3, (b - t) * 3)
    assert x >= l and y >= t
    assert x + w <= r and y + h <= b, "okno wychodzi poza obszar roboczy"
    assert w <= (r - l) - A.DECOR_W and h <= (b - t) - A.DECOR_H


def test_a_window_smaller_than_the_screen_keeps_its_size(A, root):
    x, y, w, h = A.fit_box(root, 400, 300)
    assert (w, h) == (400, 300)


def test_the_window_stands_in_the_middle_of_the_work_area(A, root):
    l, t, r, b = _work(A, root)
    x, y, w, h = A.fit_box(root, 400, 300)
    assert abs((x + w / 2) - (l + r) / 2) <= 1
    assert abs((y + h / 2) - (t + b) / 2) <= 1


def test_the_smallest_size_does_not_exceed_the_screen(A, root):
    import customtkinter as ctk
    l, t, r, b = _work(A, root)
    win = ctk.CTkToplevel(root)
    win.withdraw()
    try:
        A.fit_minsize(win, (r - l) * 2, (b - t) * 2)
        mw, mh = tkinter.Wm.minsize(win)
        assert mw <= (r - l) and mh <= (b - t)
    finally:
        win.destroy()

