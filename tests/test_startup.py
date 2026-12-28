# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""Nothing settles itself after the window is already on the screen.

Two things were happening late. The expanded menu - a window of its own, kept
ready off screen - was prepared 200 ms AFTER the main window appeared, so the
first clicks met a menu that had not loaded yet. And the layout had the last
word after the reveal: fitwrap puts a re-wrap off by WRAP_IDLE ms on purpose
(so that dragging the window edge does not re-wrap on every pixel), and at
start-up that timer could fire once the window was visible, which moves
everything below the text that re-wrapped.
"""

import io
import os

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = io.open(os.path.join(HERE, "gyracore_primer", "gui", "app.py"),
                 encoding="utf-8").read()


def _reveal():
    start = SOURCE.index("    def _reveal_window(self):")
    return SOURCE[start:SOURCE.index("    def _say_online_gone")]


def test_the_menu_is_ready_before_the_window_is_shown():
    body = _reveal()
    at_once = body.index("self._sbw_prepare()")
    shown = min(body.index('self.attributes("-alpha", 1.0)'), body.index("self.deiconify()"))
    assert at_once < shown, "the menu is still prepared after the window appears"


def test_the_layout_has_its_last_word_before_the_window_is_shown():
    body = _reveal()
    for reveal in ('self.attributes("-alpha", 1.0)', "self.deiconify()"):
        before = body[:body.index(reveal)]
        assert "self._settle_layout()" in before, \
            f"nothing settles the layout before {reveal}"


def test_settling_applies_the_re_wraps_that_are_waiting():
    start = SOURCE.index("    def _settle_layout")
    body = SOURCE[start:SOURCE.index("    def _reveal_window")]
    assert "self._flush_wraps()" in body, \
        "a re-wrap left on its timer still lands after the window is shown"
    start = SOURCE.index("    def _flush_wraps")
    # "\n    def " and not "    def ": the nested def walk() would end the slice early
    flush = SOURCE[start:SOURCE.index("\n    def ", start + 40)]
    assert "after_cancel" in flush and "wraplength" in flush
