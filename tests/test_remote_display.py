# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""Over a remote desktop the program must draw less.

The program ran smoothly on a laptop and badly on a server many times faster —
because that server was reached over Remote Desktop. Then the speed of the
machine does not matter: every redraw travels over the network. The smooth
scrolling asked for a new frame as often as the event loop allowed, so one wheel
click became tens of screen updates to send.

Where the display is remote the wheel now moves the content in one step, like an
ordinary program. Measured on a running window: the same 600 px took 104 screen
shifts locally and 5 remotely.
"""

import os
import sys
import time

import pytest


def _no_screen():
    try:
        import tkinter                                          # noqa: F401
        import customtkinter                                    # noqa: F401
    except ImportError as e:
        return str(e)
    if sys.platform.startswith("linux") and not os.environ.get("DISPLAY"):
        return "brak ekranu (DISPLAY)"
    return ""


needs_screen = pytest.mark.skipif(bool(_no_screen()), reason=_no_screen() or "ok")


# ── the detection itself: no window needed, so it runs everywhere ────────────
def _detect(**env):
    """_remote_session() with exactly this environment."""
    from gyracore_primer.gui import app
    keep = {k: os.environ.get(k) for k in
            ("GYRACORE_REMOTE", "SSH_CONNECTION", "SSH_CLIENT", "DISPLAY")}
    try:
        for k in keep:
            os.environ.pop(k, None)
        os.environ.update({k: v for k, v in env.items() if v is not None})
        return app._remote_session()
    finally:
        for k, v in keep.items():
            os.environ.pop(k, None)
            if v is not None:
                os.environ[k] = v


@pytest.mark.skipif(bool(_no_screen()), reason="potrzebny moduł okna")
def test_it_knows_a_remote_display_from_a_local_one():
    assert _detect(GYRACORE_REMOTE="1") is True, "it must be forceable for a comparison"
    assert _detect(GYRACORE_REMOTE="0") is False
    if not sys.platform.startswith("win"):
        assert _detect(DISPLAY=":0") is False, "this machine's own screen is not remote"
        assert _detect(DISPLAY="serwer:0") is True
        assert _detect(DISPLAY=":0", SSH_CONNECTION="1.2.3.4 1 5.6.7.8 22") is True


# ── and what it changes, on a real window ────────────────────────────────────
@pytest.fixture(scope="module")
def scrolling():
    import tkinter
    from gyracore_primer.gui import app as mod
    mod.record_consent(mod.load_settings())
    w = mod.GyraCorePrimerApp()
    _pump(w, 3.5)
    area = None
    for page in ("data", "env", "about"):
        w.show(page)
        _pump(w, 1.2)
        area = _scrollable(mod, w)
        if area is not None:
            break
    if area is None:
        try:
            w.destroy()
        except tkinter.TclError:
            pass
        pytest.skip("żadna strona nie ma czego przewijać w tym oknie")
    yield mod, w, area
    try:
        w.destroy()
    except tkinter.TclError:
        pass


def _pump(w, seconds):
    end = time.time() + seconds
    while time.time() < end:
        w.update()
        time.sleep(0.005)


def _scrollable(mod, w):
    found = []

    def scan(x):
        for c in x.winfo_children():
            if isinstance(c, mod.ctk.CTkScrollableFrame) and c.winfo_viewable():
                if c._parent_canvas.yview() != (0.0, 1.0):
                    found.append(c)
            scan(c)
    scan(w)
    return found[0] if found else None


def _shifts(mod, w, area, remote, clicks=5):
    """How many times the content is moved on screen for `clicks` wheel clicks."""
    cv = area._parent_canvas
    cv.yview_moveto(0)
    _pump(w, 0.3)
    counted = []
    real = cv.yview_scroll
    cv.yview_scroll = lambda *a, **k: (counted.append(1), real(*a, **k))[1]
    was = mod.REMOTE
    mod.REMOTE = remote
    try:
        class Wheel:
            delta = -120
            num = 5
            widget = area
        for _ in range(clicks):
            mod.ctk.CTkScrollableFrame._mouse_wheel_all(area, Wheel())
            _pump(w, 0.25)
        _pump(w, 0.8)
        return len(counted), cv.canvasy(0)
    finally:
        mod.REMOTE = was
        cv.yview_scroll = real


@needs_screen
def test_a_remote_display_gets_one_shift_per_wheel_click(scrolling):
    mod, w, area = scrolling
    remote_shifts, remote_px = _shifts(mod, w, area, remote=True)
    local_shifts, local_px = _shifts(mod, w, area, remote=False)
    assert remote_shifts <= 5, \
        f"{remote_shifts} screen updates for 5 clicks — the animation is still running"
    assert local_shifts > remote_shifts * 3, \
        f"local {local_shifts} vs remote {remote_shifts} — the modes do not differ"
    assert remote_px > 0 and abs(remote_px - local_px) < 2, \
        f"it scrolled a different distance: {remote_px} vs {local_px}"
