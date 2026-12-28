# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""
gyracore_primer/gui/app.py — the GyraCore Primer Design window (customtkinter).

The pages: Design · Results · Data and databases · Environment · About.
Design stays blocked until the environment check passes.
"""

import datetime
import gc
import json
import os
import queue
import re
import shutil

from gyracore_primer.system import proc
import sys
import threading
import time
import tkinter as tk
from tkinter import filedialog as _filedialog, messagebox as _messagebox

import customtkinter as ctk
from PIL import Image

from gyracore_primer.system import bridge
from gyracore_primer.data import projects
from gyracore_primer.data import runs
from gyracore_primer.version import VERSION, RELEASE_DATE
from gyracore_primer.data import datasets
from gyracore_primer.system import env
from gyracore_primer import report
from gyracore_primer import i18n
from gyracore_primer.data import migrate
from gyracore_primer.data import organisms
from gyracore_primer.assays import cloning
from gyracore_primer.assays import sanger
from gyracore_primer.assays import snp
from gyracore_primer.assays import methyl
from gyracore_primer.assays import dpcr
from gyracore_primer.i18n import tr, L

APP_NAME = report.APP_NAME
APP_VERSION = VERSION
from gyracore_primer import paths
from gyracore_primer.paths import ASSETS, CONFIG_DIR as _CFG_DIR, HOME, ROOT as HERE
CONFIG_DIR = _CFG_DIR
SETTINGS_PATH = os.path.join(CONFIG_DIR, "settings.json")
# the program folders (English names; the older "dane"/"wyniki" are moved at startup)
# HOME, not HERE: after installing from a package the program files are read-only,
# and data/ and results/ have to be created where the user may write
_MIGRATION = migrate.migrate(HOME, SETTINGS_PATH)
DEFAULT_DATA = _MIGRATION["data"]
DEFAULT_OUT = _MIGRATION["results"]

# ── the Primer Design palette (the violet from the module icon; light, dark) ──
# the icon: lavender #B08CFF -> violet #7C4DDB -> deep violet #3D1F7A
BRAND = "#7C4DDB"
BRAND_H = "#6A3CC7"
BRAND_LIGHT = "#B08CFF"
STATUS_DOT = {"checking": "#A893DD", "ready": "#4ADE80",
              "missing": "#FF9DBC"}
NAVY = "#2A1656"
NAVY2 = "#3D2378"
BG = ("#F6F4FB", "#110D1E")
CARD = ("#FFFFFF", "#19142B")
CARD2 = ("#F2EEFB", "#221B3A")
LINE = ("#E6E0F3", "#30274F")
INK = ("#1B1530", "#EEEAF8")
MUTED = ("#655B80", "#A99FC8")
OK = ("#15803D", "#4ADE80")
WARN = ("#B45309", "#FBBF24")
BAD = ("#B91C1C", "#F87171")
OKBG = ("#DCFCE7", "#0F2E1D")
WARNBG = ("#FEF3C7", "#33260A")
BADBG = ("#FEE2E2", "#3A1216")
# a red matched to the violet: the menu tiles and the status when something is missing
ALERT = "#7A2148"
ALERT_H = "#8E2A55"
ALERT_SEL = "#A33062"
ALERT_LINE = "#E0527F"
DATA_KEYS = {"local_index", "blast_db", "genome_db"}


# ══════════════════════════════════════════════════════════════════════════════
#  LANGUAGE: automatic translation of widget labels, messages and file dialogs
# ══════════════════════════════════════════════════════════════════════════════
def _install_translation():
    def wrap_text(cls, keys=("text", "placeholder_text")):
        init, conf = cls.__init__, cls.configure

        def __init__(self, *a, **kw):
            for k in keys:
                if isinstance(kw.get(k), str):
                    kw[k] = tr(kw[k])
            init(self, *a, **kw)

        def configure(self, *a, **kw):
            for k in keys:
                if isinstance(kw.get(k), str):
                    kw[k] = tr(kw[k])
            return conf(self, *a, **kw)
        cls.__init__, cls.configure = __init__, configure

    for c in (ctk.CTkLabel, ctk.CTkButton, ctk.CTkCheckBox, ctk.CTkRadioButton, ctk.CTkEntry):
        wrap_text(c)

    # segmented switches: they show the translation while the code gets the Polish value
    seg = ctk.CTkSegmentedButton
    s_init, s_conf, s_set, s_get = seg.__init__, seg.configure, seg.set, seg.get

    def _values(self, vals):
        """The field labels: the translation, a capital first letter and padding with
        spaces to an equal width (so the fields are not squeezed and the switch
        sizes itself to the labels — without a fixed width, which under Windows
        scaling left a vertical line at the right edge)."""
        f = getattr(self, "_seg_font", None) or ctk.CTkFont(size=13)
        base = {}
        for v in vals:
            t = tr(v)
            base[v] = t[:1].upper() + t[1:]
        try:
            sw = max(1, f.measure(" "))
            mw = max(f.measure(t) for t in base.values())
            disp = {v: " " * (3 + round((mw - f.measure(t)) / sw / 2)) + t
                    + " " * (3 + round((mw - f.measure(t)) / sw / 2)) for v, t in base.items()}
        except tk.TclError:
            disp = base
        self._disp = disp
        self._tr_map = {d: v for v, d in disp.items()}
        return [disp[v] for v in vals]

    def seg_init(self, *a, **kw):
        if kw.get("values"):
            # the look of the language switch: a dark pill with roomy fields
            kw.setdefault("height", 36)
            kw.setdefault("font", ctk.CTkFont(size=13))
            kw.setdefault("corner_radius", 18)
            kw.setdefault("border_width", 4)
            kw.setdefault("fg_color", "#2A1F4D")
            kw.setdefault("unselected_color", "#2A1F4D")
            kw.setdefault("unselected_hover_color", "#3A2B66")
            kw.setdefault("text_color", "#EEEAF8")
            f = kw["font"]
            self._seg_font = f if isinstance(f, ctk.CTkFont) else None
            kw["values"] = _values(self, kw["values"])
        cmd = kw.get("command")
        if cmd:
            kw["command"] = lambda v, c=cmd, w=self: c(getattr(w, "_tr_map", {}).get(v, v))
        s_init(self, *a, **kw)

    def seg_conf(self, *a, **kw):
        if kw.get("values"):
            kw["values"] = _values(self, kw["values"])
        return s_conf(self, *a, **kw)
    seg.__init__, seg.configure = seg_init, seg_conf
    seg.set = lambda self, v, *a, **k: s_set(
        self, getattr(self, "_disp", {}).get(v, tr(v)), *a, **k)
    seg.get = lambda self: getattr(self, "_tr_map", {}).get(s_get(self), s_get(self))

    # dropdown lists: only the fixed labels are translated (not project names)
    for cls in (ctk.CTkOptionMenu, ctk.CTkComboBox):
        o_set, o_conf = cls.set, cls.configure
        cls.set = (lambda f: lambda self, v, *a, **k: f(
            self, i18n.EN.get(v, v) if i18n.LANG == "en" else v, *a, **k))(o_set)

        def oconf(self, *a, _f=o_conf, **kw):
            if kw.get("values") and i18n.LANG == "en":
                kw["values"] = [i18n.EN.get(v, v) for v in kw["values"]]
            return _f(self, *a, **kw)
        cls.configure = oconf


class _TrMessageBox:
    """Message windows in the program's style (dark, centred) with the title and
    the text translated — instead of the system's standard windows. The same
    interface as tkinter.messagebox: showinfo / showwarning / showerror /
    askyesno."""

    KINDS = {"showinfo": ("info", (("OK", True, True),)),
             "showwarning": ("warning", (("OK", True, True),)),
             "showerror": ("error", (("OK", True, True),)),
             "askyesno": ("question", (("Tak", True, True), ("Nie", False, False))),
             "askokcancel": ("question", (("OK", True, True), ("Anuluj", False, False)))}

    def __getattr__(self, name):
        if name not in self.KINDS:
            fn = getattr(_messagebox, name)

            def native(title=None, message=None, **kw):
                return fn(tr(title) if title else title, tr(message) if message else message,
                          **kw)
            return native
        kind, buttons = self.KINDS[name]

        def call(title=None, message=None, parent=None, **_kw):
            try:
                return AppDialog.ask(parent, tr(title) if title else APP_NAME,
                                     tr(message) if message else "", kind, buttons)
            except Exception:                                # noqa: BLE001
                fn = getattr(_messagebox, name)              # zapasowo: okno systemu
                return fn(tr(title) if title else title, tr(message) if message else message)
        return call


class _TrFileDialog:
    def __getattr__(self, name):
        fn = getattr(_filedialog, name)

        def call(*a, **kw):
            if isinstance(kw.get("title"), str):
                kw["title"] = tr(kw["title"])
            return fn(*a, **kw)
        return call


messagebox = _TrMessageBox()
filedialog = _TrFileDialog()


def _scroll_log(line):
    """Appends a measurement line to a file in the program's data folder.

    A copy installed from a package has no console window, so a plain `print`
    would show nobody anything — while a file can simply be sent.
    """
    try:
        import datetime
        with open(os.path.join(HOME, "scroll-debug.log"), "a", encoding="utf-8") as fh:
            fh.write(f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S}  {line}\n")
    except OSError:
        pass


#: GYRACORE_SCROLL_DEBUG=1 — after every scroll the program prints the frame times.
#: It serves for reporting "the scrolling jumps": it then shows whether the frames
#: are even or one of them takes tens of times longer than the rest (and on what).
SCROLL_DEBUG = bool(os.environ.get("GYRACORE_SCROLL_DEBUG"))

#: how much the program may draw on this machine - see system/display.py
from gyracore_primer.system import display                       # noqa: E402


def _install_smooth_scroll():
    """Smooth mouse-wheel scrolling in every scrollable area.

    What used to make the content jump and "come apart" (Windows):
    1. The window is double-buffered (WS_EX_COMPOSITED). With that, Windows
       cannot simply shift the ready image of the content — at every scroll step
       the whole window is drawn anew, control by control, so some elements are
       already in their new place and some still in the old one. During
       scrolling the buffering is switched off (the image then moves as a whole,
       as in ordinary programs) and switched back on once it stops.
    2. Every shift of the content set the scroll region anew, which forced a
       redraw of the whole area — now that happens only on a resize.
    3. The animation step depended on when the timer fired (on Windows about
       every 16 ms or 31 ms), so the movement stuttered. Now the position is
       computed from the elapsed time, the shifts are in whole pixels, and
       during the animation the system timer has 1 ms resolution.
    A wheel click sets the target, the content coasts to it with damping, and
    further clicks lengthen the movement instead of interrupting it."""
    S = ctk.CTkScrollableFrame
    orig = S._mouse_wheel_all
    orig_init = S.__init__
    STEP = 120            # px per wheel click (before scaling)
    OMEGA = 46.0          # 1/s — the spring stiffness (a movement of about 0.12 s)
    FRAME_MS = 1          # ms — the next frame as soon as the event loop allows
    MAX_SPEED = 3000.0    # px/s — the upper speed limit when the wheel is spun fast
    MAX_FRAME = 32.0      # px — the furthest the content jumps in one animation frame
    FLUSH_LIMIT = 16.0    # ms — above this frame time we do not wait for a redraw

    def _region(self, _e=None):
        try:
            cv = self._parent_canvas
            bb = cv.bbox("all")
            if bb and bb != getattr(self, "_sm_bbox", None):
                self._sm_bbox = bb
                cv.configure(scrollregion=bb)
        except tk.TclError:
            pass

    def init(self, *a, **kw):
        orig_init(self, *a, **kw)
        self.bind("<Configure>", lambda e: _region(self, e))   # instead of the CTk handler

    def _bounds(self, cv):
        bb = cv.bbox("all") or (0, 0, 0, 1)
        return max(0.0, float(bb[3]) - cv.winfo_height())

    def _stop(self):
        self._sm_job = None
        _set_fast_timer(False)
        _composited_pause(self.winfo_toplevel(), False)
        display._note_frames(getattr(self, "_sm_frames", None) or [])
        if SCROLL_DEBUG:
            t = getattr(self, "_sm_frames", None) or []
            if len(t) > 2:
                d = sorted((t[i] - t[i - 1]) * 1000 for i in range(1, len(t)))
                pr = getattr(self, "_sm_parts", None) or []
                extra = ""
                if pr:
                    sc = sorted(x for x, _y in pr)
                    fl = sorted(y for _x, y in pr)
                    extra = (f"  [przesunięcie {sc[len(sc) // 2]:.1f} ms"
                             f"  odrysowanie {fl[len(fl) // 2]:.1f} ms]")
                comp = getattr(self.winfo_toplevel(), "_hf_composited", False)
                # how many elements the scrolled content holds — with expensive drawing
                # it shows at once whether it is a heavy page or something shared
                kinds, tall, page = {}, (0, "-"), "?"
                try:
                    page = str(getattr(_root(), "current", "?"))
                    n_w, stack = 0, [self]
                    while stack and n_w < 5000:
                        w_ = stack.pop()
                        kids = w_.winfo_children()
                        n_w += len(kids)
                        for k in kids:
                            cls = type(k).__name__
                            kinds[cls] = kinds.get(cls, 0) + 1
                            try:
                                h_k = k.winfo_height()
                            except tk.TclError:
                                h_k = 0
                            if h_k > tall[0]:
                                tall = (h_k, cls)
                        stack.extend(kids)
                    bb = self._parent_canvas.bbox("all") or (0, 0, 0, 0)
                    h_c = int(bb[3] - bb[1])
                except tk.TclError:
                    n_w, h_c = -1, -1
                top = ", ".join(f"{c} {n}" for c, n in
                                sorted(kinds.items(), key=lambda kv: -kv[1])[:5])
                line = (f"[przewijanie] klatek {len(d)}  mediana {d[len(d) // 2]:.1f} ms  "
                        f"95% {d[int(len(d) * 0.95)]:.1f} ms  najdłuższa {d[-1]:.1f} ms{extra}"
                        f"  bufor okna: {'tak' if comp else 'nie'}"
                        f"  pulpit zdalny: {'tak' if display.REMOTE else 'nie'}"
                        f"  bateria: {'tak' if display.on_battery() else 'nie'}"
                        f"  tryb oszczędny: {'tak' if display.frugal_draw() else 'nie'}"
                        f"\n    strona: {page}  elementów: {n_w}  wysokość treści: {h_c} px"
                        f"  najwyższa: {tall[1]} {tall[0]} px\n    rodzaje: {top}")
                print(line, flush=True)
                _scroll_log(line)      # to a file as well: a copy from a package has no console
            self._sm_frames = []
            self._sm_parts = []

    def _anim(self):
        cv = self._parent_canvas
        try:
            now = time.perf_counter()
            # measured on every scroll, not only when debugging: this is what tells
            # the program the computer has stopped keeping up (_note_frames)
            frames = getattr(self, "_sm_frames", None) or []
            frames.append(now)
            del frames[:-240]
            self._sm_frames = frames
            dt = min(0.05, max(0.0, now - self._sm_t))
            self._sm_t = now
            # a critically damped spring: the speed changes smoothly even when
            # further wheel clicks move the target mid-movement
            cap = MAX_SPEED * _wscale(self)
            n = max(1, int(dt / 0.002))
            h = dt / n
            for _ in range(n):
                acc = OMEGA * OMEGA * (self._sm_target - self._sm_pos) - 2.0 * OMEGA * self._sm_v
                self._sm_v = max(-cap, min(cap, self._sm_v + acc * h))
                before = self._sm_target - self._sm_pos
                self._sm_pos += self._sm_v * h
                if before * (self._sm_target - self._sm_pos) < 0:   # bez „odbicia”
                    self._sm_pos, self._sm_v = self._sm_target, 0.0
                    break
            if abs(self._sm_target - self._sm_pos) < 1.0 and abs(self._sm_v) < 14.0:
                self._sm_pos = self._sm_target
                self._sm_v = 0.0
            cur = int(round(cv.canvasy(0)))
            dy = int(round(self._sm_pos)) - cur
            if dy:
                # One frame does not move the content further than MAX_FRAME. When a frame
                # takes longer than it should (a slower computer, a redraw of
                # the whole window), the movement spreads over more frames instead of
                # jumping half a screen — which is what is seen as "jumping".
                cap = max(8, int(round(MAX_FRAME * _wscale(self))))
                if abs(dy) > cap:
                    dy = cap if dy > 0 else -cap
                    self._sm_pos = float(cur + dy)   # the model sticks to what is on screen
                t0 = time.perf_counter()
                cv.yview_scroll(dy, "units")
                sync = getattr(self, "_sm_sync", None)
                if sync is not None:
                    sync()                   # menu: ten sam ruch w drugim zestawie pozycji
                t1 = time.perf_counter()
                # The shift and the redraw in the same frame — but only when
                # the computer can afford it. When the last frame took longer than
                # FLUSH_LIMIT, the redraw is left to the ordinary event loop: waiting
                # for it inside a frame turned smooth movement into jumps.
                if (now - getattr(self, "_sm_prev", now)) * 1000.0 <= FLUSH_LIMIT:
                    cv.update_idletasks()
                t2 = time.perf_counter()
                if SCROLL_DEBUG:
                    self._sm_parts = (getattr(self, "_sm_parts", None) or []) + [
                        ((t1 - t0) * 1000.0, (t2 - t1) * 1000.0)]
            self._sm_prev = now
            if self._sm_pos == self._sm_target or (dy and int(round(cv.canvasy(0))) == cur):
                self._sm_target = self._sm_pos = float(cv.canvasy(0))
                self._sm_v = 0.0
                _stop(self)
                return
            self._sm_job = self.after(FRAME_MS, lambda: _anim(self))
        except tk.TclError:
            self._sm_job = None
            _set_fast_timer(False)

    def smooth(self, event):
        try:
            if not self.winfo_exists() or getattr(self, "_shift_pressed", False):
                return orig(self, event) if self.winfo_exists() else None
            if sys.platform.startswith("win"):
                notches = -event.delta / 120.0
            elif sys.platform == "darwin":
                notches = -event.delta / 3.0
            else:
                notches = -1.0 if getattr(event, "num", 5) == 4 else 1.0
            if not _takes_wheel(self, event.widget, notches > 0):
                return None
            cv = self._parent_canvas
            if cv.yview() == (0.0, 1.0):
                return None
            if display.frugal_draw():
                # a remote desktop sends a screenful per frame; a computer on its
                # battery, or one simply too slow, cannot draw them in time. One
                # step per wheel click then beats an animation that stutters.
                if not getattr(self, "_sm_px", False):
                    self._sm_px = True
                    cv.configure(yscrollincrement=1)
                here = int(round(cv.canvasy(0)))
                want = max(0.0, min(here + notches * STEP * _wscale(self),
                                    _bounds(self, cv)))
                t0 = time.perf_counter()
                cv.yview_scroll(int(round(want)) - here, "units")
                display._note_shift((time.perf_counter() - t0) * 1000.0)
                return None
            if not getattr(self, "_sm_px", False):
                self._sm_px = True
                cv.configure(yscrollincrement=1)     # shifts of 1 px
            busy = getattr(self, "_sm_job", None) is not None
            if not busy:
                self._sm_pos = float(cv.canvasy(0))
                self._sm_target = self._sm_pos
                self._sm_v = 0.0
                self._sm_t = time.perf_counter()
            # The target does not run far ahead of the content. On a slower computer frames
            # take tens of milliseconds, so wheel clicks have time to pile up:
            # with the old allowance (6 clicks or 1.5 screens) the content kept going
            # for half a page after the wheel stopped. The allowance is now
            # two clicks, at most half the visible height.
            lead = min(2 * STEP * _wscale(self), 0.5 * cv.winfo_height())
            tgt = self._sm_target + notches * STEP * _wscale(self)
            tgt = max(self._sm_pos - lead, min(self._sm_pos + lead, tgt))
            self._sm_target = max(0.0, min(tgt, _bounds(self, cv)))
            if not busy and self._sm_target != self._sm_pos:
                _composited_pause(self.winfo_toplevel(), True)
                _set_fast_timer(True)
                self._sm_job = self.after(1, lambda: _anim(self))
        except (tk.TclError, AttributeError):
            return None
        return None

    S.__init__ = init
    S._mouse_wheel_all = smooth


def _textbox_edge(tb, down):
    """Whether a text field has nothing left to scroll in that direction."""
    try:
        first, last = tb.yview()
    except (tk.TclError, AttributeError, TypeError, ValueError):
        return True
    if first <= 0.0 and last >= 1.0:
        return True                       # the whole text is visible
    return last >= 1.0 if down else first <= 0.0


def _takes_wheel(frame, widget, down):
    """Whether the wheel over this widget should scroll THIS page.

    CustomTkinter hands the wheel to a text field for good: it was enough to
    move the mouse over a sequence field and the page stopped scrolling until
    the mouse left it. The field still scrolls — but only while it has something
    to scroll; at its own end it gives the wheel back to the page, as in a
    browser. The scrollbar and its thumb do not swallow the wheel either — what
    counts is the page they stand on. A nested list with its own scrolling still
    handles itself.
    """
    w, box = widget, None
    while w is not None:
        if w is frame or w is frame._parent_canvas:
            # a text field gives the wheel back only once it has nothing left
            # to scroll — and only to THE page it stands on
            return _textbox_edge(box, down) if box is not None else True
        if isinstance(w, ctk.CTkScrollbar):
            # the scrollbar stands BESIDE the canvas, not in it — only this page's own one
            return w is getattr(frame, "_scrollbar", None)
        if box is None and isinstance(w, ctk.CTkTextbox):
            box = w
        if isinstance(w, ctk.CTkScrollableFrame):
            if w._parent_canvas is frame._parent_canvas:
                return _textbox_edge(box, down) if box is not None else True
            return False                  # a nested list scrolls itself
        w = getattr(w, "master", None)
    return False


_FAST_TIMER = [0]


def _set_fast_timer(on):
    """Windows: a 1 ms system timer resolution for the duration of the animation
    only - and never on a battery, where it costs power and buys nothing,
    because there is no animation to time then."""
    if not IS_WIN:
        return
    if on and display.on_battery():
        return
    try:
        import ctypes
        if on and not _FAST_TIMER[0]:
            ctypes.windll.winmm.timeBeginPeriod(1)
            _FAST_TIMER[0] = 1
        elif not on and _FAST_TIMER[0]:
            ctypes.windll.winmm.timeEndPeriod(1)
            _FAST_TIMER[0] = 0
    except Exception:                                        # noqa: BLE001
        pass


def _composited_pause(win, pause):
    """Windows: removes the window's double buffering while scrolling and restores
    it 0.4 s after it stops (without forcing a redraw of the window)."""
    if not IS_WIN or not getattr(win, "_hf_composited", False):
        return
    try:
        import ctypes
        u = ctypes.windll.user32
        hwnd = u.GetParent(int(win.winfo_id())) or int(win.winfo_id())
        GWL_EXSTYLE, WS_EX_COMPOSITED = -20, 0x02000000
        job = getattr(win, "_hf_comp_job", None)
        if job:
            win.after_cancel(job)
            win._hf_comp_job = None
        st = u.GetWindowLongW(hwnd, GWL_EXSTYLE)
        if pause:
            if st & WS_EX_COMPOSITED:
                u.SetWindowLongW(hwnd, GWL_EXSTYLE, st & ~WS_EX_COMPOSITED)
        else:
            def back():
                win._hf_comp_job = None
                try:
                    s2 = u.GetWindowLongW(hwnd, GWL_EXSTYLE)
                    if not s2 & WS_EX_COMPOSITED:
                        u.SetWindowLongW(hwnd, GWL_EXSTYLE, s2 | WS_EX_COMPOSITED)
                except Exception:                            # noqa: BLE001
                    pass
            win._hf_comp_job = win.after(400, back)
    except Exception:                                        # noqa: BLE001
        pass


def win_drop_layered(win):
    """Windows: removes the "layered" style (WS_EX_LAYERED) from the window.

    The program window appears without a jump because it is built invisible
    (`-alpha 0`) and becomes visible only once it is ready (`-alpha 1`). Tk
    leaves the WS_EX_LAYERED style on the window afterwards — and every redraw
    of such a window goes through the system's composition manager, which on a
    large window costs tens of milliseconds. Once the window is shown the style
    is no longer needed, so we take it off.
    """
    if not IS_WIN:
        return False
    try:
        import ctypes
        u = ctypes.windll.user32
        hwnd = u.GetParent(int(win.winfo_id())) or int(win.winfo_id())
        GWL_EXSTYLE, WS_EX_LAYERED = -20, 0x00080000
        st = u.GetWindowLongW(hwnd, GWL_EXSTYLE)
        if not st & WS_EX_LAYERED:
            return False
        u.SetWindowLongW(hwnd, GWL_EXSTYLE, st & ~WS_EX_LAYERED)
        # SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_FRAMECHANGED
        u.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 0x0002 | 0x0001 | 0x0004 | 0x0020)
        u.RedrawWindow(hwnd, None, None, 0x0001 | 0x0004 | 0x0080)   # INVALIDATE|ERASE|ALLCHILDREN
        return True
    except Exception:                                        # noqa: BLE001
        return False


def _install_window_icon():
    """CustomTkinter dialogs (CTkToplevel) on Windows used to swap their icon
    after 0.2 s for the blue CustomTkinter icon — here they always get the
    program's violet icon."""
    T = ctk.CTkToplevel

    def _icon(self):
        try:
            ico = os.path.join(ASSETS, "primer_design_icon.ico")
            if sys.platform.startswith("win") and os.path.isfile(ico):
                self.iconbitmap(ico)
        except Exception:                                    # noqa: BLE001
            pass
    T._windows_set_titlebar_icon = _icon


# HTTPS: the certificates Windows trusts (an antivirus / a university network
# intercepting HTTPS)
try:
    from gyracore_primer.system import net
    net.install([os.path.join(CONFIG_DIR, net.CA_NAME),
                    os.path.join(CONFIG_DIR, net.USER_CA_NAME)])
except Exception:                                            # noqa: BLE001
    net = None

_install_translation()


# ── cleaning up Tk objects in the window thread only ────────────────────────
# Tk fonts, variables and images delete themselves in __del__. When Python
# collects them
# along the way in a worker thread (a download, BLAST, a data check), every such
# deletion waits for the window thread — background work could be many times
# slower because of it (especially after the window was rebuilt). A deletion
# from another
# thread is therefore deferred and carried out in the window thread
# (_drain_tk_garbage in the event loop).
_TK_DEFERRED: list = []
_MAIN_THREAD = threading.main_thread()


def _defer_tk_del(cls):
    orig = cls.__dict__.get("__del__")
    if orig is None or getattr(orig, "_hf_deferred", False):
        return

    def __del__(self, _orig=orig):
        if threading.current_thread() is _MAIN_THREAD:
            _orig(self)
        else:
            _TK_DEFERRED.append((_orig, self))      # the finalizer will be called by the window thread
    __del__._hf_deferred = True
    cls.__del__ = __del__


def _drain_tk_garbage():
    while _TK_DEFERRED:
        fn, obj = _TK_DEFERRED.pop()
        try:
            fn(obj)
        except Exception:                                    # noqa: BLE001
            pass


try:
    import tkinter.font as _tkfont
    for _cls in (_tkfont.Font, tk.Variable, tk.Image):
        _defer_tk_del(_cls)
    try:
        from PIL import ImageTk as _ImageTk
        _defer_tk_del(_ImageTk.PhotoImage)
    except Exception:                                        # noqa: BLE001
        pass
except Exception:                                            # noqa: BLE001
    pass
def _install_scrollbar_speedup():
    """The scrollbar: without redrawing in place and without flushing the event
    queue.

    At every position change CustomTkinter draws the scrollbar anew and calls
    `update_idletasks()` at the end of the drawing. That second part is
    dangerous here: it flushes the **whole** queue of the window's deferred
    tasks in the middle of a scrolling frame, so one frame could take tens of
    times longer than the rest — and that is exactly what is seen as the content
    "jumping". The scrollbar will be drawn anyway once the window returns to its
    ordinary event loop.

    The second gain is while the window is being built: the scrollbar position
    is then set many times in a row with the thumb in the same place — such a
    draw is skipped entirely.
    """
    SB = ctk.CTkScrollbar
    orig_set = SB.set

    def set_(self, start_value, end_value):
        try:
            px = (self.winfo_height() if self._orientation == "vertical"
                  else self.winfo_width())
            if px > 1:
                key = (int(float(start_value) * px), int(float(end_value) * px), px)
                if key == getattr(self, "_hf_set", None):
                    self._start_value = float(start_value)
                    self._end_value = float(end_value)
                    return None
                self._hf_set = key
        except Exception:                                    # noqa: BLE001
            pass
        cv = getattr(self, "_canvas", None)
        if cv is None:
            return orig_set(self, start_value, end_value)
        cv.update_idletasks = lambda: None       # tylko na czas rysowania suwaka
        try:
            return orig_set(self, start_value, end_value)
        finally:
            cv.__dict__.pop("update_idletasks", None)

    SB.set = set_


_install_smooth_scroll()
_install_scrollbar_speedup()
_install_window_icon()


def readonly(box):
    """A read-only text field (the progress log): nothing can be typed, pasted or
    deleted in it, but the text can be selected and copied. The program appends
    lines as before (the field's state stays "normal")."""
    tb = getattr(box, "_textbox", box)
    NAV = {"Left", "Right", "Up", "Down", "Home", "End", "Prior", "Next",
           "Shift_L", "Shift_R", "Control_L", "Control_R"}

    def key(e):
        if e.keysym in NAV:
            return None
        if e.state & 0x4 and e.keysym.lower() in ("c", "a", "insert"):
            return None                                    # kopiuj, zaznacz wszystko
        return "break"
    tb.bind("<Key>", key)
    for ev in ("<<Paste>>", "<<Cut>>", "<<Clear>>", "<<PasteSelection>>", "<Button-2>"):
        tb.bind(ev, lambda _e: "break")
    try:
        tb.configure(insertwidth=0, cursor="arrow")        # no blinking cursor
    except tk.TclError:
        pass
    return box


# font families in order: the first one available on the system (Windows → Linux)
UI_FAMILIES = ("Segoe UI Variable Text", "Segoe UI", "Inter", "Noto Sans", "Source Sans 3",
               "DejaVu Sans", "Liberation Sans")
MONO_FAMILIES = ("Cascadia Mono", "Consolas", "JetBrains Mono", "DejaVu Sans Mono",
                 "Liberation Mono")
_FAM_CACHE = {}


def ui_family(mono=False):
    """The first available font family — the same one across the whole program."""
    key = "mono" if mono else "ui"
    if key not in _FAM_CACHE:
        try:
            import tkinter.font as tkfont
            have = set(tkfont.families())
        except Exception:                                    # noqa: BLE001
            have = set()
        want = MONO_FAMILIES if mono else UI_FAMILIES
        fam = next((f for f in want if f in have), None)
        if fam is None and mono:
            fam = "Courier"        # a fixed character width matters more here than the looks
        _FAM_CACHE[key] = fam
    return _FAM_CACHE[key]


def _font(size=13, weight="normal", mono=False):
    fam = ui_family(mono)
    return ctk.CTkFont(family=fam, size=size, weight=weight) if fam else \
        ctk.CTkFont(size=size, weight=weight)


def load_settings() -> dict:
    try:
        with open(SETTINGS_PATH, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def save_blast_dir(path: str) -> None:
    """Stores the BLAST+ folder in the settings (after the NCBI package is
    downloaded), so that it is known after a restart as well."""
    cfg = load_settings()
    cfg["blast_bin"] = path
    save_settings(cfg)


def save_settings(cfg: dict) -> None:
    os.makedirs(CONFIG_DIR, exist_ok=True)
    data = dict(cfg)
    with open(SETTINGS_PATH, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)


# ══════════════════════════════════════════════════════════════════════════════
#  ZGODA PRZY PIERWSZYM URUCHOMIENIU
# ══════════════════════════════════════════════════════════════════════════════
LEGAL_DOCS = ("DISCLAIMER.pl.md", "DISCLAIMER.md",
              "PRIVACY_POLICY.pl.md", "PRIVACY_POLICY.md")


class ConsentDeclined(Exception):
    """The user did not accept the terms — the program does not start."""


def legal_fingerprint() -> str:
    """A fingerprint of the content of the disclaimer and the privacy policy.

    Consent is asked for again when those documents change: consent to the old
    text is not consent to the new one.
    """
    import hashlib
    h = hashlib.sha256()
    for name in LEGAL_DOCS:
        try:
            with open(paths.doc(name), "rb") as fh:
                h.update(fh.read())
        except OSError:
            h.update(b"?")
    return h.hexdigest()[:16]


def consent_given(cfg: dict) -> bool:
    return (cfg.get("consent") or {}).get("legal") == legal_fingerprint()


def record_consent(cfg: dict) -> None:
    cfg["consent"] = {"legal": legal_fingerprint(), "version": APP_VERSION,
                      "date": datetime.datetime.now().strftime("%Y-%m-%d %H:%M")}
    save_settings(cfg)


class ConsentDialog(ctk.CTkToplevel):
    """The terms to read before the first run.

    Shown before the program window appears at all. Without consent the program
    closes — there is no using it "alongside" the terms. The language can be
    switched here: nobody should accept terms they do not understand.
    """

    POINTS = [
        ("Wyniki są propozycją do sprawdzenia, nie gwarancją.",
         "Results are a proposal to be tested, not a guarantee."),
        ("Każdy zestaw trzeba sprawdzić doświadczalnie (MIQE / dMIQE).",
         "Every set must be tested experimentally (MIQE / dMIQE)."),
        ("Program służy wyłącznie do badań — nie jest wyrobem medycznym "
         "ani narzędziem diagnostycznym.",
         "The program is for research use only — it is not a medical device "
         "or a diagnostic tool."),
        ("Twórca nie ponosi odpowiedzialności za wyniki, koszty ani decyzje "
         "podjęte na ich podstawie.",
         "The author accepts no liability for results, costs or decisions taken "
         "on their basis."),
        ("Program działa lokalnie i nie wysyła twoich sekwencji do twórcy.",
         "The program runs locally and sends none of your sequences to the author."),
    ]

    def __init__(self, parent, on_lang=None):
        super().__init__(parent)
        self.withdraw()
        self.accepted = False
        self._on_lang = on_lang
        self.configure(fg_color=BG)
        self._body = None
        self._build()
        self.protocol("WM_DELETE_WINDOW", self._decline)
        self.bind("<Escape>", lambda _e=None: self._decline())
        self.after(10, self._show)

    # ── the content ───────────────────────────────────────────────────────────
    def _build(self):
        """The whole content anew — after a language switch nothing of the old one
        is left."""
        if self._body is not None:
            self._body.destroy()
        self.title(L(f"{APP_NAME} — warunki używania", f"{APP_NAME} — terms of use"))
        box = ctk.CTkFrame(self, fg_color=CARD, corner_radius=16, border_width=1,
                           border_color=LINE)
        box.pack(fill="both", expand=True, padx=12, pady=12)
        self._body = box
        head = ctk.CTkFrame(box, fg_color="transparent")
        head.pack(fill="x", padx=22, pady=(20, 2))
        ctk.CTkLabel(head, text=L("Zanim zaczniesz", "Before you start"),
                     font=_font(22, "bold"), text_color=INK, anchor="w").pack(side="left")
        self.lang = LangSwitch(head, self._globe(), i18n.LANG, self._switch_lang)
        self.lang.pack(side="right")
        ctk.CTkLabel(box, text=L(
            f"{APP_NAME} {APP_VERSION} — przeczytaj i potwierdź, żeby używać programu.",
            f"{APP_NAME} {APP_VERSION} — read and confirm to use the program."),
            font=_font(13), text_color=MUTED, anchor="w").pack(fill="x", padx=22, pady=(0, 12))
        for pl, en in self.POINTS:
            row = ctk.CTkFrame(box, fg_color="transparent")
            row.pack(fill="x", padx=22, pady=2)
            ctk.CTkLabel(row, text="•", font=_font(13, "bold"), text_color=BRAND_LIGHT,
                         width=14).pack(side="left", anchor="n")
            ctk.CTkLabel(row, text=L(pl, en), font=_font(13), text_color=INK, anchor="w",
                         justify="left", wraplength=640).pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(box, text=L(
            "Pełna treść — wyłączenie odpowiedzialności i polityka prywatności:",
            "Full text — disclaimer and privacy policy:"),
            font=_font(12, "bold"), text_color=MUTED, anchor="w").pack(
            fill="x", padx=22, pady=(14, 4))
        self.text = ctk.CTkTextbox(box, font=_font(12), fg_color=NAVY2, text_color=INK,
                                   wrap="word", corner_radius=10, height=230)
        self.text.pack(fill="both", expand=True, padx=22)
        tb = self.text._textbox
        tb.tag_configure("h1", font=_font(16, "bold"))
        tb.tag_configure("h2", font=_font(13, "bold"), foreground=BRAND_LIGHT, spacing1=10)
        tb.tag_configure("b", font=_font(12, "bold"))
        md_list_tags(self.text, _wscale(self))
        self._fill()
        self.text.configure(state="disabled")
        row = ctk.CTkFrame(box, fg_color="transparent")
        row.pack(fill="x", padx=22, pady=(14, 20))
        ctk.CTkLabel(row, text=L("Bez zgody program się zamknie.",
                                 "Without consent the program will close."),
                     font=_font(12), text_color=MUTED, anchor="w").pack(side="left")
        primary_button(row, L("Akceptuję", "I accept"), self._accept, width=150).pack(
            side="right", padx=(8, 0))
        ghost_button(row, L("Nie akceptuję", "I do not accept"), self._decline,
                     width=150).pack(side="right")

    def _globe(self):
        try:
            return ctk.CTkImage(Image.open(paths.asset("nav", "globe.png")), size=(18, 18))
        except Exception:                                    # noqa: BLE001
            return None

    def _switch_lang(self, code):
        """The language is switched here and stays — in the program window after
        consent too."""
        i18n.set_lang(code)
        if self._on_lang:
            self._on_lang(code)
        self._build()

    def _fill(self):
        pl = i18n.LANG != "en"
        for name in (("DISCLAIMER.pl.md" if pl else "DISCLAIMER.md"),
                     ("PRIVACY_POLICY.pl.md" if pl else "PRIVACY_POLICY.md")):
            try:
                with open(paths.doc(name), encoding="utf-8") as fh:
                    md = fh.read()
            except OSError:
                md = L(f"Brak pliku {name}", f"Missing file {name}")
            md_insert(self.text, md)
            self.text.insert("end", "\n")

    # ── okno ─────────────────────────────────────────────────────────────────
    def _show(self):
        self.update_idletasks()
        try:
            x, y, w, h = fit_box(self, max(780, self.winfo_width()),
                                 max(650, self.winfo_height()))
            self.minsize(min(780, w), min(650, h))
            tk.Wm.geometry(self, f"{w}x{h}+{x}+{y}")
        except tk.TclError:
            pass
        self.deiconify()
        self.lift()
        self.grab_set()
        self.focus_force()

    def _accept(self):
        self.accepted = True
        self.destroy()

    def _decline(self):
        self.accepted = False
        self.destroy()


def ask_consent(parent, cfg: dict) -> None:
    """Asks for consent when there has been none yet or when the terms have
    changed.

    The language chosen on this screen becomes the program's language — someone
    who switches the terms to English does not want a Polish window right
    afterwards.
    """
    if consent_given(cfg):
        return
    dlg = ConsentDialog(parent, on_lang=lambda code: cfg.update(lang=code))
    parent.wait_window(dlg)
    if not dlg.accepted:
        raise ConsentDeclined()
    record_consent(cfg)


# ══════════════════════════════════════════════════════════════════════════════
#  ELEMENTY POMOCNICZE
# ══════════════════════════════════════════════════════════════════════════════
def _wscale(widget):
    try:
        return ctk.ScalingTracker.get_widget_scaling(widget) or 1.0
    except Exception:                                        # noqa: BLE001
        return 1.0


def autowrap(label, container, pad=36):
    """Wrapping a label's text to the container's current width. CustomTkinter's
    wrap width is in units before the screen scaling — we divide by the scaling
    (Windows 125/150 %), otherwise the text runs outside the container."""
    def _cfg(e):
        w = max(120, int((e.width - pad) / _wscale(label)))
        if getattr(label, "_hf_wrap", None) != w:
            label._hf_wrap = w
            try:
                label.configure(wraplength=w)
            except tk.TclError:
                pass
    container.bind("<Configure>", _cfg, add="+")


#: by how many pixels the width has to change before the wrapping is recomputed
WRAP_STEP = 12
#: po tylu ms ciszy zmieniamy zawijanie przy zmianie rozmiaru okna
WRAP_IDLE = 60


#: wiersz listy w dokumencie: „- ” albo „1. ” / „1) ”
MD_NUM = re.compile(r"^(\d+[.)])\s+(.+)$")


def md_list_tags(box, sc=1.0):
    """List indentation in a text field: the bullet or the number stands in its own
    column, and a wrapped line under the TEXT of the item — not under the bullet
    or the number."""
    tb = getattr(box, "_textbox", box)
    first = int(14 * sc)
    step = int(30 * sc)
    ind = first + step
    # the tab stop has to sit EXACTLY where the wrapped line starts
    # (lmargin2). The positions count from the left edge of the field; when the tab
    # lands
    # na lewo od znacznika, Tk przesuwa tekst tylko o 8 px i pierwszy wiersz stoi
    # elsewhere than the rest. The next stops: the second list level and a spare.
    tb.configure(tabs=(ind, ind + step, ind + 2 * step))
    tb.tag_configure("li", lmargin1=first, lmargin2=ind)
    tb.tag_configure("li2", lmargin1=ind, lmargin2=ind + step)   # punkt w punkcie
    tb.tag_configure("mark", foreground=BRAND_LIGHT)


def md_insert(box, md):
    """Simple Markdown into a text field: headings, bold, bullets and numbering.

    The window decides where lines break, not the file — the lines of one
    paragraph (or of one item) are joined. A bullet and a number get a hanging
    indent: the following lines stand level with the text, not with the marker.
    Requires the tags "h1", "h2", "b" and md_list_tags().
    """
    def item(t):
        t = t.lstrip()
        return t.startswith("- ") or bool(MD_NUM.match(t))

    def depth(t):
        """A bullet inside a bullet: an indent of at least two spaces in the file."""
        return 1 if item(t) and (len(t) - len(t.lstrip())) >= 2 else 0

    lines = []
    for raw in md.splitlines():
        prev = lines[-1] if lines else ""
        # an indented line that is NOT a new bullet continues the previous one
        if raw.strip() and prev and not raw.startswith(("#", "|")) and not item(raw) \
                and not prev.startswith(("#", "|")):
            lines[-1] = prev.rstrip() + " " + raw.strip()
        else:
            lines.append(raw)
    for line in lines:
        if line.startswith("# "):
            box.insert("end", line[2:] + "\n", "h1")
            continue
        if line.startswith("## "):
            box.insert("end", line[3:] + "\n", "h2")
            continue
        li = ("li2",) if depth(line) else ("li",)
        bare = line.lstrip()
        num = MD_NUM.match(bare)
        mark, body, tag = "", line, ()
        if bare.startswith("- "):
            mark, body, tag = ("◦" if li == ("li2",) else "•"), bare[2:], li
        elif num:
            mark, body, tag = num.group(1), num.group(2), li
        elif line.startswith("|"):
            cells = [x.strip() for x in line.strip("|").split("|")]
            if set("".join(cells)) <= set("-: "):
                continue                     # wiersz „|---|---|” tabeli Markdown
            mark, body, tag = "•", "  —  ".join(cells), ("li",)
        if mark:
            box.insert("end", mark + "\t", tag + ("mark",))
        for k, part in enumerate(body.replace("`", "").split("**")):
            box.insert("end", part, tag + (("b",) if k % 2 else ()))
        box.insert("end", "\n", tag)


def bullet_row(parent, text, color=None, size=12, wraplength=280, mark="•"):
    """A list item as two columns: the marker and the text beside it.

    A "• ..." label in one widget looks right only up to the first wrap — the
    following lines then start under the bullet. Here the bullet has a column of
    its own, so wrapped text stands level with the text.
    """
    col = MUTED if color is None else color
    row = ctk.CTkFrame(parent, fg_color="transparent", height=1)
    # the same font as the text: a bold marker has a taller line and in a
    # one-line item it would stand slightly higher than the text beside it
    ctk.CTkLabel(row, text=mark, font=_font(size), text_color=col, width=14,
                 anchor="nw", justify="left").pack(side="left", anchor="n")
    # „nw” po obu stronach: przy jednowierszowym punkcie etykieta ma 28 px
    # height, and text centred vertically would stand lower than the marker
    fitwrap(ctk.CTkLabel(row, text=text, font=_font(size), text_color=col, anchor="nw",
                         justify="left", wraplength=wraplength),
            minw=60).pack(side="left", fill="x", expand=True, anchor="n", padx=(2, 0))
    return row


def fitwrap(label, minw=80, pad=4):
    """A label wraps to the width it was given in the layout (pack fill="x" or
    grid sticky="we") — it never runs outside its place.

    While the window edge is dragged, the change of wrapping is **deferred**
    until the size stops changing, and the width is rounded down to WRAP_STEP.
    Without that every pixel of width changed the wrapping, a change of wrapping
    forced a new layout, and a new layout produced further <Configure> events —
    one drag of the mouse could fire thousands of them. The first setting (when
    the label does not know its width yet) happens at once: dialogs compute
    their size from it before they are shown.
    """
    def _apply(w):
        label._hf_job = None
        if getattr(label, "_hf_wrap", None) == w:
            return
        label._hf_wrap = w
        try:
            label.configure(wraplength=w)
        except tk.TclError:
            pass

    def _cfg(e):
        w = max(minw, int((e.width - pad) / _wscale(label)))
        w = max(minw, w - w % WRAP_STEP)
        if getattr(label, "_hf_wrap", None) is None:
            _apply(w)                       # the first time: at once, with no delay
            return
        if getattr(label, "_hf_wrap", None) == w or getattr(label, "_hf_want", None) == w:
            return
        label._hf_want = w
        job = getattr(label, "_hf_job", None)
        if job is not None:
            try:
                label.after_cancel(job)
            except (tk.TclError, ValueError):
                pass
        try:
            label._hf_job = label.after(WRAP_IDLE, lambda: _apply(label._hf_want))
        except tk.TclError:
            pass
    tk.Misc.bind(label, "<Configure>", _cfg, "+")
    return label
class Card(ctk.CTkFrame):
    def __init__(self, master, title=None, subtitle=None, **kw):
        opts = dict(fg_color=CARD, corner_radius=14, border_width=1, border_color=LINE)
        opts.update(kw)
        super().__init__(master, **opts)
        self.body = self
        if title:
            ctk.CTkLabel(self, text=title, font=_font(15, "bold"), text_color=INK,
                         anchor="w").pack(fill="x", padx=18, pady=(14, 0))
        if subtitle:
            lb = ctk.CTkLabel(self, text=subtitle, font=_font(12), text_color=MUTED, anchor="w",
                              justify="left", wraplength=300)
            lb.pack(fill="x", padx=18, pady=(2, 0))
            fitwrap(lb)


class Pill(ctk.CTkLabel):
    COLORS = {"ok": (OKBG, OK), "warn": (WARNBG, WARN), "bad": (BADBG, BAD),
              "info": (("#EDE7FF", "#271A4F"), ("#5B32C0", "#C7B6FF"))}

    def __init__(self, master, text="", state="info", **kw):
        bg, fg = self.COLORS[state]
        super().__init__(master, text=f"  {text}  ", fg_color=bg, text_color=fg,
                         corner_radius=11, font=_font(11, "bold"), height=22, **kw)

    def set(self, text, state):
        bg, fg = self.COLORS[state]
        self.configure(text=f"  {text}  ", fg_color=bg, text_color=fg)


#: Every button with a label has ONE height and a width from one grid.
#: The primary button used to be 4 px taller than an ordinary one, and the widths
#: „na oko” (80, 90, 100, 110, 120, 130, 140, 150, 160, 170) — dwa przyciski obok
#: each other looked as if they came from two different programs.
BTN_H = 34            # the height of every button with a label
BTN_STEP = 10         # widths only in multiples of 10 px
BTN_MIN = 90          # the narrowest button with a label (smaller ones are icon buttons)
BTN_GAP = 10          # the gap between neighbouring buttons


def _btn_opts(opts, kw):
    """A shared size: one height, the width rounded up to the grid."""
    opts.update(kw)
    w = opts.get("width")
    if isinstance(w, (int, float)) and w >= 60:        # 36 px is an icon button
        opts["width"] = int(max(BTN_MIN, -(-int(w) // BTN_STEP) * BTN_STEP))
    opts["height"] = kw.get("height", BTN_H)
    return opts


def primary_button(master, text, command, **kw):
    opts = _btn_opts(dict(fg_color=BRAND, hover_color=BRAND_H, text_color="#FFFFFF",
                          corner_radius=10, font=_font(13, "bold")), kw)
    return ctk.CTkButton(master, text=text, command=command, **opts)


def ghost_button(master, text, command, **kw):
    opts = _btn_opts(dict(fg_color="transparent", hover_color=CARD2, border_width=1,
                          border_color=LINE, text_color=INK, corner_radius=10,
                          font=_font(12)), kw)
    return ctk.CTkButton(master, text=text, command=command, **opts)


def _mix(c1, c2, t):
    """A colour between two others — t = 0 gives c1, t = 1 gives c2."""
    t = max(0.0, min(1.0, t))
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02X%02X%02X" % tuple(int(round(x + (y - x) * t)) for x, y in zip(a, b))


#: the light end of the gradient of the divider line in the menu
RULE_HI = "#DCD2F7"
LANG_BG = "#1C1038"
LANG_LINE = "#4A3384"


class LangSwitch(ctk.CTkFrame):
    """The language switch as in GyraCore: a pill with a globe and two codes; the
    chosen language on a filled background."""

    def __init__(self, master, globe, lang, command):
        super().__init__(master, fg_color=LANG_BG, corner_radius=19, border_width=1,
                         border_color=LANG_LINE, height=38)
        self._cmd = command
        ctk.CTkLabel(self, text="", image=globe, width=26).pack(side="left", padx=(10, 4),
                                                                pady=5)
        self.btn = {}
        for code in ("en", "pl"):
            b = ctk.CTkButton(self, text=code.upper(), width=54, height=28, corner_radius=14,
                              font=_font(13, "bold"), border_width=0,
                              command=lambda c=code: self._click(c))
            b.pack(side="left", padx=(0, 5 if code == "pl" else 2), pady=5)
            self.btn[code] = b
        self.set(lang)

    def set(self, lang):
        lang = (lang or "pl").lower()
        for code, b in self.btn.items():
            on = code == lang
            b.configure(fg_color=BRAND if on else "transparent",
                        hover_color=BRAND_H if on else NAVY2,
                        text_color="#FFFFFF" if on else "#A99FC8")

    def _click(self, code):
        self.set(code)
        self._cmd(code)


class PillSeg(ctk.CTkFrame):
    """A switch of several options in the style of the language switch: a dark
    pill with a border, fields of equal width, the chosen field on a violet
    background. (Instead of CTkSegmentedButton, which under Windows 125 %
    scaling left a vertical line at the right edge.) The labels are translated
    and start with a capital letter; get() and command receive the original
    value."""

    def __init__(self, master, values, command=None, font_size=13, **_ignored):
        super().__init__(master, fg_color=LANG_BG, corner_radius=20, border_width=1,
                         border_color=LANG_LINE, height=40)
        self._cmd = command
        self._value = None
        self.btn = {}
        f = _font(font_size)
        labels = {}
        for v in values:
            t = tr(v)
            # a capital first letter — except for names such as "qPCR", "mRNA"
            labels[v] = t if t[1:2].isupper() else t[:1].upper() + t[1:]
        try:
            w = max(f.measure(t) for t in labels.values()) + 40
        except tk.TclError:
            w = 140
        for i, v in enumerate(values):
            b = ctk.CTkButton(self, text=labels[v], width=w, height=30, corner_radius=15,
                              font=f, border_width=0, command=lambda x=v: self._click(x))
            b.pack(side="left", padx=(8 if i == 0 else 0, 8 if i == len(values) - 1 else 2),
                   pady=5)
            self.btn[v] = b
        self._paint()

    def _paint(self):
        for v, b in self.btn.items():
            on = v == self._value
            b.configure(fg_color=BRAND if on else "transparent",
                        hover_color=BRAND_H if on else NAVY2,
                        text_color="#FFFFFF" if on else "#CFC4EE")

    def set(self, value):
        if value in self.btn and value != self._value:
            self._value = value
            self._paint()

    def get(self):
        return self._value

    def _click(self, value):
        """A change of value — together with whatever the switch changes in the
        window — under the "Loading..." cover (the program's rule: nothing is
        drawn in front of the user)."""
        if value == self._value:
            return

        def apply():
            self.set(value)
            if self._cmd:
                self._cmd(value)
        covered = getattr(self.winfo_toplevel(), "_covered", None)
        if covered is not None:                    # every switch in the program window
            covered(apply)
        else:
            apply()


IS_WIN = sys.platform == "win32"

if IS_WIN:
    # An application id of our own: the Windows taskbar then shows the program's icon
    # (not Python's) and groups the program's windows separately.
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            "GyraCore.PrimerDesign")
    except Exception:                                        # noqa: BLE001
        pass


# On Windows CTkToplevel hides the window while creating it and calls update()
# (to change the
# title bar colour). With a double-buffered window the drawing loop can then fail
# to
# return — the program "loads forever". We switch that off and set the dark title
# bar ourselves (win_dark_titlebar), without update().
ctk.CTkToplevel._deactivate_windows_window_header_manipulation = True


def win_dark_titlebar(win):
    """Windows 10/11: a dark window title bar (DWM), without hiding the window."""
    if not IS_WIN:
        return
    try:
        import ctypes
        hwnd = ctypes.windll.user32.GetParent(int(win.winfo_id())) or int(win.winfo_id())
        val = ctypes.c_int(1)
        for attr in (20, 19):          # DWMWA_USE_IMMERSIVE_DARK_MODE (nowy, przed 20H1)
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(
                    hwnd, attr, ctypes.byref(val), ctypes.sizeof(val)) == 0:
                break
    except Exception:                                        # noqa: BLE001
        pass


class _Win32:
    """Windows: the cursor and the windows straight from the system (no Tk) — it
    works even when the program window is not active (e.g. right after startup,
    before the first click)."""

    def __init__(self):
        import ctypes
        from ctypes import wintypes
        self.ct, self.wt = ctypes, wintypes
        u = ctypes.windll.user32
        u.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
        u.WindowFromPoint.argtypes = [wintypes.POINT]
        u.WindowFromPoint.restype = wintypes.HWND
        u.GetAncestor.argtypes = [wintypes.HWND, ctypes.c_uint]
        u.GetAncestor.restype = wintypes.HWND
        u.GetParent.argtypes = [wintypes.HWND]
        u.GetParent.restype = wintypes.HWND
        u.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                   ctypes.c_int, ctypes.c_int, ctypes.c_uint]
        self.u = u

    def cursor(self):
        pt = self.wt.POINT()
        self.u.GetCursorPos(self.ct.byref(pt))
        return pt

    def top_at_cursor(self):
        """(x, y, the top-level window under the cursor)."""
        pt = self.cursor()
        h = self.u.WindowFromPoint(pt)
        return pt.x, pt.y, (self.u.GetAncestor(h, 2) if h else None)     # GA_ROOT

    def top_of(self, widget):
        h = self.u.GetParent(int(widget.winfo_id())) or int(widget.winfo_id())
        return self.u.GetAncestor(h, 2) or h

    def show_at(self, widget, x, y, w, h):
        """Showing a window above the others WITHOUT activating it."""
        self.u.SetWindowPos(self.top_of(widget), 0, x, y, w, h,
                            0x0010 | 0x0040)                 # NOACTIVATE | SHOWWINDOW

    def move(self, widget, x, y):
        self.u.SetWindowPos(self.top_of(widget), 0, x, y, 0, 0,
                            0x0001 | 0x0004 | 0x0010)        # NOSIZE | NOZORDER | NOACTIVATE


_W32 = None


def win32():
    global _W32
    if _W32 is None and IS_WIN:
        try:
            _W32 = _Win32()
        except Exception:                                    # noqa: BLE001
            _W32 = False
    return _W32 or None


def win_double_buffer(win):
    """Windows: double buffering of the whole window's drawing (WS_EX_COMPOSITED).
    A window with many nested Tk controls is then drawn as a whole rather than
    piece by piece, so it does not flicker while being rebuilt or resized.
    To switch it off: the environment variable HF_NO_COMPOSITED=1."""
    if not IS_WIN or os.environ.get("HF_NO_COMPOSITED"):
        return False
    try:
        import ctypes
        u = ctypes.windll.user32
        hwnd = u.GetParent(int(win.winfo_id())) or int(win.winfo_id())
        GWL_EXSTYLE, WS_EX_COMPOSITED = -20, 0x02000000
        st = u.GetWindowLongW(hwnd, GWL_EXSTYLE)
        if not st & WS_EX_COMPOSITED:
            u.SetWindowLongW(hwnd, GWL_EXSTYLE, st | WS_EX_COMPOSITED)
            u.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0004 | 0x0020)
        win._hf_composited = True
        return True
    except Exception:                                        # noqa: BLE001
        return False


class Splash(tk.Toplevel):
    """A splash screen as in GyraCore: the program's mark, its name and a loading
    bar. The program window appears only once everything is built, drawn and
    checked (the environment, the data)."""

    BGC, LINEC, TRACK, FILL = "#170F2E", "#3A2A6B", "#2E2452", "#9B7BFF"

    def __init__(self, master, scale=1.0):
        super().__init__(master)
        self.overrideredirect(True)
        self.configure(bg=self.LINEC)
        x, y, W, H = fit_box(self, int(440 * scale), int(330 * scale))
        self.geometry(f"{W}x{H}+{x}+{y}")
        try:
            self.attributes("-topmost", True)
        except tk.TclError:
            pass
        box = tk.Frame(self, bg=self.BGC)
        box.place(x=1, y=1, relwidth=1, relheight=1, width=-2, height=-2)
        self._icon = None
        try:
            from PIL import ImageTk
            im = Image.open(os.path.join(ASSETS, "primer_design_icon_128.png"))
            n = int(104 * scale)
            self._icon = ImageTk.PhotoImage(im.resize((n, n), Image.LANCZOS))
            tk.Label(box, image=self._icon, bg=self.BGC).pack(pady=(int(34 * scale), 10))
        except Exception:                                    # noqa: BLE001
            tk.Frame(box, bg=self.BGC, height=int(60 * scale)).pack()
        fam = "Segoe UI" if IS_WIN else "DejaVu Sans"
        tk.Label(box, text="GyraCore", bg=self.BGC, fg="#CBBCF2",
                 font=(fam, 10, "bold")).pack()
        tk.Label(box, text="Primer Design", bg=self.BGC, fg="#FFFFFF",
                 font=(fam, 18, "bold")).pack()
        tk.Label(box, text=f"{tr('wersja')} {APP_VERSION}", bg=self.BGC, fg="#A893DD",
                 font=(fam, 9)).pack(pady=(0, int(14 * scale)))
        self.bw = int(300 * scale)
        self.bh = max(6, int(8 * scale))
        self.cv = tk.Canvas(box, width=self.bw + self.bh, height=self.bh + 2, bg=self.BGC,
                            highlightthickness=0, bd=0)
        self.cv.pack()
        r = self.bh / 2 + 1
        self.cv.create_line(r, r, self.bw + r - 1, r, fill=self.TRACK, width=self.bh,
                            capstyle="round")
        self.bar = self.cv.create_line(r, r, r + 1, r, fill=self.FILL, width=self.bh,
                                       capstyle="round")
        self._r = r
        self.msg = tk.Label(box, text="", bg=self.BGC, fg="#A99FC8", font=(fam, 9))
        self.msg.pack(pady=(int(10 * scale), 0))
        self.shown = 0.0
        self.target = 0.0
        self._anim()

    def step(self, frac, text=None):
        self.target = max(self.target, min(1.0, frac))
        if text:
            self.msg.configure(text=tr(text))

    def _draw(self):
        r = self._r
        self.cv.coords(self.bar, r, r, r + max(1, self.bw * self.shown) - 1, r)

    def _anim(self):
        if not self.winfo_exists():
            return
        if self.shown < self.target:
            self.shown = min(self.target, self.shown + max(0.004, (self.target - self.shown) * 0.18))
            self._draw()
        self.after(16, self._anim)

    def paint(self):
        """Refreshing the splash screen while the window is being built (the event
        loop is not running yet)."""
        self.shown = self.target
        self._draw()
        self.update_idletasks()
        try:
            self.update()
        except tk.TclError:
            pass


class RebuildCover(tk.Toplevel):
    """A loading screen for the time the window is rebuilt (a language change).
    This is a SEPARATE borderless window placed exactly over the program window
    — rebuilding the program window cannot cover it. The spinner turns during
    the rebuild (tick())."""

    BGC = "#110D1E"

    def __init__(self, master, text, rect=None, icon=True, topmost=True):
        super().__init__(master, bg=self.BGC, highlightthickness=0, bd=0)
        self.withdraw()
        self.overrideredirect(True)
        master.update_idletasks()
        if rect is None:
            rect = (master.winfo_rootx(), master.winfo_rooty(), master.winfo_width(),
                    master.winfo_height())
        x, y, w, h = rect
        tk.Wm.geometry(self, f"{max(100, w)}x{max(100, h)}+{x}+{y}")
        if topmost:
            try:
                self.attributes("-topmost", True)
            except tk.TclError:
                pass
        box = tk.Frame(self, bg=self.BGC)
        box.place(relx=0.5, rely=0.45, anchor="center")
        self._icon = None
        try:
            if icon:
                from PIL import ImageTk
                im = Image.open(os.path.join(ASSETS, "primer_design_icon_128.png"))
                self._icon = ImageTk.PhotoImage(im.resize((72, 72), Image.LANCZOS))
                tk.Label(box, image=self._icon, bg=self.BGC).pack(pady=(0, 14))
        except Exception:                                    # noqa: BLE001
            pass
        self.cv = tk.Canvas(box, width=46, height=46, bg=self.BGC, highlightthickness=0, bd=0)
        self.cv.pack()
        self.cv.create_oval(5, 5, 41, 41, outline="#30274F", width=4)
        self.arc = self.cv.create_arc(5, 5, 41, 41, start=90, extent=100, style="arc",
                                      outline="#9B7BFF", width=4)
        tk.Label(box, text=text, bg=self.BGC, fg="#A99FC8",
                 font=("Segoe UI" if IS_WIN else "DejaVu Sans", 11)).pack(pady=(12, 0))
        self._angle = 90
        self._t = 0.0
        self.deiconify()
        self.lift()
        self._spin()

    def tick(self):
        """Turning the spinner during the rebuild (the event loop is busy then)."""
        now = time.time()
        if now - self._t < 0.03:
            return
        self._t = now
        self._angle = (self._angle - 24) % 360
        try:
            self.cv.itemconfigure(self.arc, start=self._angle)
            self.cv.update_idletasks()
        except tk.TclError:
            pass

    def _spin(self):
        if not self.winfo_exists():
            return
        self._t = 0.0
        self.tick()
        self.after(160 if display.frugal_draw() else 40, self._spin)


class Loader(tk.Frame):
    """The "Loading..." cover: it covers the area where the cards are being built
    and disappears only once everything is drawn (with no flickering
    elements)."""

    BGC = "#110D1E"

    def __init__(self, master):
        super().__init__(master, bg=self.BGC, highlightthickness=0, bd=0)
        self.cv = tk.Canvas(self, width=44, height=44, bg=self.BGC, highlightthickness=0, bd=0)
        self.lbl = tk.Label(self, text="", bg=self.BGC, fg="#A99FC8",
                            font=("Segoe UI", 11))
        self._angle, self._job, self._shown = 0, None, False
        self._token = 0

    def cover(self, x, y, w, h, text, spinner_after=180):
        """Covers the rectangle at once; the spinner appears when the loading takes
        longer than spinner_after ms (short transitions stay quiet)."""
        self._token += 1
        tok = self._token
        if w is None:                                    # the whole window
            tk.Place.place_configure(self, x=0, y=0, width=0, height=0, relwidth=1,
                                     relheight=1)
        else:
            tk.Place.place_configure(self, x=x, y=y, width=max(1, w), height=max(1, h),
                                     relwidth=0, relheight=0)
        self.lift()
        self.cv.place_forget()
        self.lbl.place_forget()
        self.lbl.configure(text=text)
        self._shown = True
        self.after(spinner_after, lambda: self._spin_start(tok))

    def _spin_start(self, tok):
        if not self._shown or tok != self._token:
            return
        self.cv.place(relx=0.5, rely=0.42, anchor="center")
        self.lbl.place(relx=0.5, rely=0.42, y=38, anchor="center")
        self._spin()

    def _spin(self):
        if not self._shown:
            return
        self.cv.delete("all")
        self.cv.create_oval(6, 6, 38, 38, outline="#30274F", width=4)
        self.cv.create_arc(6, 6, 38, 38, start=self._angle, extent=100, style="arc",
                           outline="#9B7BFF", width=4)
        self._angle = (self._angle - 18) % 360
        self._job = self.after(30, self._spin)

    def uncover(self):
        self._shown = False
        self._token += 1
        if self._job:
            self.after_cancel(self._job)
            self._job = None
        tk.Place.place_forget(self)


#: the window frame and the title bar — `geometry` gives the size of the inside,
#: and the system adds the border to it; without that allowance a window
#: "full height"
#: would stick out of the work area and slide under the taskbar
DECOR_W, DECOR_H = 16, 56

#: the work area remembered from the size of the maximized program window —
#: X11 has no simple way of asking about the taskbar, but a maximized window
#: knows it
_WORK_SEEN = {}


def remember_work_area(win):
    """Remembers the screen's work area from the size of the maximized window.

    On Windows the system is asked about it (GetMonitorInfo), but on X11 systems
    there is no simple way to ask — a window in the "maximized" state, however,
    gets exactly the area without the taskbar, so it is enough to read it once.
    """
    if IS_WIN:
        return
    try:
        x, y = win.winfo_rootx(), win.winfo_rooty()
        w, h = win.winfo_width(), win.winfo_height()
        sw, sh = win.winfo_screenwidth(), win.winfo_screenheight()
    except tk.TclError:
        return
    if w > 400 and h > 300 and w <= sw and h <= sh:
        _WORK_SEEN[(sw, sh)] = (x, y, x + w, y + h)


def _win_monitor_work(w32, widget):
    """Windows: the work area of THE monitor the window stands on."""
    try:
        ct, wt = w32.ct, w32.wt

        class _MonitorInfo(ct.Structure):
            _fields_ = [("cbSize", wt.DWORD), ("rcMonitor", wt.RECT),
                        ("rcWork", wt.RECT), ("dwFlags", wt.DWORD)]

        u = ct.windll.user32
        hwnd = u.GetParent(int(widget.winfo_id())) or int(widget.winfo_id())
        mon = u.MonitorFromWindow(hwnd, 2)               # MONITOR_DEFAULTTONEAREST
        if not mon:
            return None
        mi = _MonitorInfo()
        mi.cbSize = ct.sizeof(_MonitorInfo)
        if u.GetMonitorInfoW(mon, ct.byref(mi)):
            r = mi.rcWork
            if r.right > r.left and r.bottom > r.top:
                return int(r.left), int(r.top), int(r.right), int(r.bottom)
    except Exception:                                    # noqa: BLE001
        return None
    return None


def work_area(widget, over=None):
    """The work area (without the taskbar) of the monitor the window stands on.

    With two monitors what counts is the one the program window is on —
    otherwise a dialog could "run away" to the main monitor.
    """
    w32 = win32()
    if w32 is not None:
        got = _win_monitor_work(w32, over if over is not None else widget)
        if got:
            return got
        try:
            r = w32.wt.RECT()
            if w32.ct.windll.user32.SystemParametersInfoW(0x0030, 0, w32.ct.byref(r), 0):
                return r.left, r.top, r.right, r.bottom
        except Exception:                                # noqa: BLE001
            pass
    try:
        sw, sh = widget.winfo_screenwidth(), widget.winfo_screenheight()
    except tk.TclError:
        return 0, 0, 1280, 800
    return _WORK_SEEN.get((sw, sh)) or (0, 0, sw, sh)


def fit_box(widget, w_px, h_px, over=None):
    """The size and position of a window that certainly fits on the screen.

    Returns (x, y, width, height): the size clipped to the work area (with an
    allowance for the window frame), the position centred on the window `over`
    and, when there is none, on the middle of the work area. The window never
    slides under the taskbar and never sticks out of the screen, on a small
    laptop either.
    """
    l, t, r, b = work_area(widget, over)
    w_px = max(240, min(int(w_px), (r - l) - DECOR_W))
    h_px = max(180, min(int(h_px), (b - t) - DECOR_H))
    x, y = center_xy(widget, w_px, h_px, over=over)
    return x, y, w_px, h_px


def fit_minsize(win, w_px, h_px, over=None):
    """The smallest window size, but no larger than the screen can hold. Without
    this a window with a `minsize` larger than the screen could not fit in the
    work area (e.g. 1040 × 660 on a 1366 × 768 laptop with a taskbar)."""
    l, t, r, b = work_area(win, over)
    try:
        win.minsize(max(240, min(int(w_px), (r - l) - DECOR_W)),
                    max(180, min(int(h_px), (b - t) - DECOR_H)))
    except tk.TclError:
        pass


def center_xy(widget, w_px, h_px, over=None):
    """The top left corner of a w_px × h_px window: centred on the window `over`
    (if it is visible) or on the middle of the screen's work area."""
    l, t, r, b = work_area(widget, over)
    try:
        if over is not None and over.winfo_viewable() and over.winfo_width() > 200:
            x = over.winfo_rootx() + (over.winfo_width() - w_px) // 2
            y = over.winfo_rooty() + (over.winfo_height() - h_px) // 2
        else:
            raise tk.TclError
    except tk.TclError:
        x, y = l + (r - l - w_px) // 2, t + (b - t - h_px) // 2
    x = max(l, min(x, r - w_px))
    y = max(t, min(y, b - h_px))
    return x, y


def _root():
    return tk._default_root                                    # noqa: SLF001


class _Dim:
    """One dimming of the program window for all the pop-up windows (dialogs,
    messages, the progress window). A counter: when one window replaces another
    the dimming neither disappears nor flickers."""
    cover = None
    count = 0
    job = None


def dim_acquire():
    app = _root()
    if app is None:
        return
    _Dim.count += 1
    if _Dim.job is not None:
        try:
            app.after_cancel(_Dim.job)
        except (tk.TclError, ValueError):
            pass
        _Dim.job = None
    try:
        if _Dim.cover is None or not _Dim.cover.winfo_exists():
            _Dim.cover = DimCover(app)
            _Dim.cover.on_moved = lambda: app.after_idle(_raise_popups)
    except tk.TclError:
        _Dim.cover = None


def dim_release():
    app = _root()
    _Dim.count = max(0, _Dim.count - 1)
    if _Dim.count or app is None:
        return

    def hide():
        _Dim.job = None
        if _Dim.count == 0 and _Dim.cover is not None:
            _Dim.cover.close()
            _Dim.cover = None
    try:
        _Dim.job = app.after(150, hide)          # is another window about to open?
    except tk.TclError:
        hide()


def dim_for(win):
    """Dims the program window for as long as `win` exists.

    The dimming used to be given back only by the closing method of each dialog
    (`_done`, `_close`). A window closed any other way - the system X button
    without its own handler, a failure in the middle of building it, `destroy()`
    from somewhere else - left the counter raised, and the semi-transparent cover
    stayed over the program and swallowed every click. Tk reports every
    destruction, so that is what gives the dimming back now.
    """
    dim_acquire()
    state = {"on": True}

    def off(e=None):
        if e is not None and e.widget is not win:
            return                               # a child widget, not the window itself
        if state["on"]:
            state["on"] = False
            dim_release()
    try:
        win.bind("<Destroy>", off, add="+")
    except (tk.TclError, AttributeError):
        # nothing to hang the dimming on - give it back at once rather than leave
        # a cover nobody will ever remove
        off()
    return off


def popups_open():
    """Is any dialog of the program actually on the screen?

    Only windows with a title bar count. The program also keeps borderless ones
    the whole time it runs (the expanded menu ready off screen, the dropdown
    lists, the tooltips, the covers) — those are not what the dimming is for.
    """
    app = _root()
    if app is None:
        return False

    def walk(w):
        for c in w.winfo_children():
            if isinstance(c, tk.Toplevel):
                try:
                    if c.winfo_viewable() and not c.wm_overrideredirect():
                        return True
                except tk.TclError:
                    pass
                if walk(c):
                    return True
        return False
    try:
        return walk(app)
    except tk.TclError:
        return False


def dim_abandon():
    """The dimming has nothing left to dim — it goes away and stops counting."""
    _Dim.count = 0
    cv, _Dim.cover = _Dim.cover, None
    if cv is not None:
        cv.close()


def _raise_popups():
    """The pop-up windows above the dimming (in the order they were opened)."""
    app = _root()
    if app is None:
        return

    def walk(w):
        for c in w.winfo_children():
            if isinstance(c, tk.Toplevel) and not isinstance(c, (DimCover, RebuildCover)):
                try:
                    if c.winfo_viewable():
                        c.lift()
                except tk.TclError:
                    pass
                walk(c)
    try:
        walk(app)
    except tk.TclError:
        pass


class AppDialog(ctk.CTkToplevel):
    """A message window in the program's style: the kind icon (information,
    warning, error, question), the text and the buttons. Modal, centred over the
    program window, Enter = the default button, Esc = cancel."""

    ICONS = {"info": ("i", "#9B7BFF"), "warning": ("!", "#FBBF24"), "error": ("✕", "#F87171"),
             "question": ("?", "#9B7BFF")}

    def __init__(self, parent, title, message, kind, buttons):
        super().__init__(parent)
        self.withdraw()
        self.result = None
        self._cancel = next((v for _l, v, d in buttons if not d), buttons[0][1])
        self.title(title)
        self.configure(fg_color=BG)
        self.resizable(False, False)
        box = ctk.CTkFrame(self, fg_color=CARD, corner_radius=16, border_width=1,
                           border_color=LINE)
        box.pack(fill="both", expand=True, padx=12, pady=12)
        body = ctk.CTkFrame(box, fg_color="transparent")
        body.pack(fill="x", padx=20, pady=(20, 8))
        sym, col = self.ICONS.get(kind, self.ICONS["info"])
        ic = ctk.CTkFrame(body, width=40, height=40, corner_radius=20, fg_color=NAVY2)
        ic.pack(side="left", anchor="n")
        ic.pack_propagate(False)
        ctk.CTkLabel(ic, text=sym, text_color=col, font=_font(18, "bold"),
                     fg_color="transparent").place(relx=0.5, rely=0.5, anchor="center")
        col_ = ctk.CTkFrame(body, fg_color="transparent")
        col_.pack(side="left", fill="x", expand=True, padx=(14, 0))
        heading = {"info": "Informacja", "warning": "Uwaga", "error": "Błąd",
                   "question": "Potwierdzenie"}.get(kind, "")
        if title and title != APP_NAME:
            heading = title
        ctk.CTkLabel(col_, text=heading, font=_font(15, "bold"), text_color=INK, anchor="w",
                     justify="left", wraplength=400).pack(fill="x")
        ctk.CTkLabel(col_, text=message, font=_font(13), text_color=MUTED, anchor="w",
                     justify="left", wraplength=400).pack(fill="x", pady=(6, 0))
        row = ctk.CTkFrame(box, fg_color="transparent")
        row.pack(fill="x", padx=20, pady=(12, 18))
        default_btn = None
        for label, value, is_default in reversed(buttons):
            mk = primary_button if is_default else ghost_button
            b = mk(row, tr(label), lambda v=value: self._done(v), width=110)
            b.pack(side="right", padx=(8, 0))
            if is_default:
                default_btn = value
        self.bind("<Return>", lambda _e=None: self._done(default_btn))
        self.bind("<KP_Enter>", lambda _e=None: self._done(default_btn))
        self.bind("<Escape>", lambda _e=None: self._done(self._cancel))
        self.protocol("WM_DELETE_WINDOW", lambda: self._done(self._cancel))
        # the size from the content, the position centred on the program window / screen
        self.update_idletasks()
        req = (self.winfo_reqwidth(), self.winfo_reqheight())
        x, y, w, h = fit_box(self, req[0], req[1], over=parent)
        tk.Wm.geometry(self, f"+{x}+{y}" if (w, h) == req else f"{w}x{h}+{x}+{y}")
        try:
            if parent is not None and parent.winfo_viewable():
                self.transient(parent)
        except tk.TclError:
            pass
        dim_for(self)                              # the program window dimmed
        self.deiconify()
        win_dark_titlebar(self)
        self.lift()
        self.after(30, self._grab)

    def _grab(self):
        try:
            self._prev_grab = self.grab_current()       # e.g. the progress window
            self.grab_set()
            self.focus_force()
        except tk.TclError:
            pass

    def _done(self, value):
        self.result = value
        prev = getattr(self, "_prev_grab", None)
        try:
            self.grab_release()
        except tk.TclError:
            pass
        self.destroy()                       # <Destroy> gives the dimming back
        if prev is not None and prev is not self:
            try:
                if prev.winfo_exists():
                    prev.grab_set()                     # poprzednie okno znowu blokuje
            except tk.TclError:
                pass

    @classmethod
    def ask(cls, parent, title, message, kind, buttons):
        parent = parent or _root()
        d = cls(parent, title, message, kind, buttons)
        parent.wait_window(d)
        return d.result


def _fmt_size(n):
    """Rozmiar danych: GB od 0,1 GB, mniejsze w MB."""
    return f"{n / 1e9:.2f} GB" if n >= 1e8 else f"{max(n / 1e6, 0.1):.1f} MB"


class ScrollDropdown(tk.Toplevel):
    """A dropdown list of a combobox with a fixed height and scrolling (instead of
    the system menu, which with a long list takes up the whole screen). The
    entries "──  ... ──" are group headers (they cannot be selected)."""

    MAX_H = 380
    ROW_H = 30

    def __init__(self, combo):
        super().__init__(combo, bg=CARD2[1] if isinstance(CARD2, (tuple, list)) else CARD2)
        self.withdraw()
        self.overrideredirect(True)
        self.combo = combo
        sc = _wscale(combo)
        values = list(combo.cget("values"))
        w = combo.winfo_width()
        n_items = len(values)
        h = int(min(self.MAX_H * sc, (n_items * self.ROW_H + 12) * sc))
        frame = ctk.CTkFrame(self, fg_color=CARD2, corner_radius=8, border_width=1,
                             border_color=LINE)
        frame.pack(fill="both", expand=True)
        body = ctk.CTkScrollableFrame(frame, fg_color=CARD2, corner_radius=0,
                                      height=int(h / sc) - 12)
        body.pack(fill="both", expand=True, padx=2, pady=4)
        cur = combo.get()
        self._sel = None
        for v in values:
            if not v:
                continue
            if v.startswith("──"):
                ctk.CTkLabel(body, text=v.strip("─ ").strip(), font=_font(11, "bold"),
                             text_color=MUTED, anchor="w", height=self.ROW_H - 4).pack(
                    fill="x", padx=10, pady=(6, 0))
                continue
            on = v == cur or v.split(" — ")[0] == cur
            b = ctk.CTkButton(body, text=v, anchor="w", height=self.ROW_H - 4, corner_radius=6,
                              fg_color=NAVY2 if on else "transparent", hover_color=NAVY2,
                              text_color=INK, font=_font(12),
                              command=lambda v=v: self._pick(v))
            b.pack(fill="x", padx=4, pady=1)
            if on:
                self._sel = b
        # below the field (or above it, when there is no room on the screen)
        l_, t_, r_, b_ = work_area(combo, over=combo.winfo_toplevel())
        x = combo.winfo_rootx()
        y = combo.winfo_rooty() + combo.winfo_height() + 2
        if y + h > b_:
            y = max(t_, combo.winfo_rooty() - h - 2)
        x = max(l_, min(x, r_ - max(w, int(300 * sc))))
        tk.Wm.geometry(self, f"{max(w, int(300 * sc))}x{h}+{x}+{y}")
        self.deiconify()
        self.lift()
        try:
            self.attributes("-topmost", True)
        except tk.TclError:
            pass
        self.bind("<Escape>", lambda _e: self.close())
        self.bind("<Button-1>", self._outside, add="+")
        self.after(30, self._grab)
        if self._sel is not None:
            self.after(60, lambda: self._scroll_to(body))

    def _scroll_to(self, body):
        try:
            self.update_idletasks()
            cv = body._parent_canvas
            total = cv.bbox("all")[3] or 1
            y = self._sel.winfo_y() - cv.winfo_height() / 3
            cv.yview_moveto(max(0.0, y / total))
        except (tk.TclError, TypeError, AttributeError):
            pass

    def _grab(self):
        try:
            self.grab_set()
            self.focus_set()
        except tk.TclError:
            pass

    def _outside(self, e):
        x, y = e.x_root, e.y_root
        if not (self.winfo_rootx() <= x <= self.winfo_rootx() + self.winfo_width()
                and self.winfo_rooty() <= y <= self.winfo_rooty() + self.winfo_height()):
            self.close()

    def _pick(self, v):
        self.close()
        self.combo._dropdown_callback(v)

    def close(self):
        try:
            self.grab_release()
            self.destroy()
        except tk.TclError:
            pass


def scroll_dropdown(combo):
    """A combobox with a scrollable list of fixed height."""
    state = {"dd": None}

    def open_(_e=None):
        dd = state["dd"]
        if dd is not None:
            try:
                if dd.winfo_exists():
                    dd.close()
                    state["dd"] = None
                    return
            except tk.TclError:
                pass
        if str(combo.cget("state")) == "disabled" or not combo.cget("values"):
            return
        state["dd"] = ScrollDropdown(combo)
    if isinstance(combo, ctk.CTkOptionMenu):              # the whole field opens the list
        combo._canvas.bind("<Button-1>", open_)
        combo._text_label.bind("<Button-1>", open_)
    else:
        for tag in ("right_parts", "dropdown_arrow"):
            combo._canvas.tag_bind(tag, "<Button-1>", open_)
    return combo


def _hush_resize(widget):
    """Unbinds the resize handler in a window and in everything inside it.

    A window being closed resizes its widgets, and customtkinter then draws them
    once more — after they have ceased to exist. On the console that left a
    trace after every closing of a window with a scrollable list.
    """
    try:
        tk.Misc.unbind(widget, "<Configure>")      # we skip the customtkinter overlay,
    except tk.TclError:                            # which does not let this be unbound
        pass
    try:
        kids = widget.winfo_children()
    except tk.TclError:
        return
    for k in kids:
        _hush_resize(k)


class DialogBase(ctk.CTkToplevel):
    """Shared by the dialogs: showing a ready window centred on its parent, a
    "Loading..." cover of its own for layout changes, and closing."""

    def _show(self, parent, size=None):
        self.update_idletasks()
        want = size or (self.winfo_reqwidth(), self.winfo_reqheight())
        x, y, w_, h_ = fit_box(self, want[0], want[1], over=parent)
        if size or (w_, h_) != tuple(want):
            # the size imposed or clipped to the screen — we set it directly
            tk.Wm.geometry(self, f"{w_}x{h_}+{x}+{y}")
        else:
            tk.Wm.geometry(self, f"+{x}+{y}")
        try:
            self.transient(parent)
        except tk.TclError:
            pass
        dim_for(self)                              # the program window dimmed, unclickable
        self.deiconify()
        win_dark_titlebar(self)
        self.lift()
        self.after(30, self._grab)

    def _grab(self):
        try:
            self.grab_set()
            self.focus_force()
        except tk.TclError:
            pass

    def _covered(self, fn):
        """A change in the window under the "Loading..." cover (as in the program
        window): the cover over the window → the change → the cover disappears
        once it is drawn."""
        if getattr(self, "_cov", None) is not None:
            fn()
            return
        try:
            self.update_idletasks()
            rect = (self.winfo_rootx(), self.winfo_rooty(), self.winfo_width(),
                    self.winfo_height())
            self._cov = RebuildCover(self, tr("Wczytywanie…"), rect=rect, icon=False,
                                     topmost=True)
        except tk.TclError:
            self._cov = None
            fn()
            return

        def run():
            try:
                fn()
                self.update_idletasks()
            except tk.TclError:
                pass
            self.after(150, drop)

        def drop():
            cv, self._cov = self._cov, None
            if cv is not None:
                try:
                    cv.destroy()
                except tk.TclError:
                    pass
        self.after(40, run)

    def _close(self):
        try:
            self.grab_release()
            # the window disappears first and its widgets stop listening for resizes:
            # otherwise a scrollable list keeps drawing itself after the window is gone
            # (customtkinter then calls a draw on a canvas that no longer exists)
            self.withdraw()
            _hush_resize(self)
        except tk.TclError:
            pass
        self.destroy()                       # <Destroy> gives the dimming back


class OrderDialog(DialogBase):
    """The options of the oligonucleotide order sheet (which pairs, the scale, the
    purification, the probe's dye and quencher). result = a dict of options or
    None."""

    def __init__(self, parent, has_probe):
        super().__init__(parent)
        self.withdraw()
        self.result = None
        self.title(tr("Zamówienie oligonukleotydów"))
        self.configure(fg_color=BG)
        self.resizable(False, False)
        box = ctk.CTkFrame(self, fg_color=CARD, corner_radius=16, border_width=1,
                           border_color=LINE)
        box.pack(fill="both", expand=True, padx=12, pady=12)
        ctk.CTkLabel(box, text="Zamówienie oligonukleotydów", font=_font(16, "bold"),
                     text_color=INK, anchor="w").pack(fill="x", padx=20, pady=(18, 2))
        ctk.CTkLabel(box, text="Arkusz z nazwami, sekwencjami, skalą i oczyszczaniem — do "
                               "wklejenia w formularz zamówienia (Excel lub CSV, z zakładką "
                               "w formacie IDT).", font=_font(12), text_color=MUTED,
                     anchor="w", justify="left", wraplength=470).pack(fill="x", padx=20)
        from gyracore_primer.assays import order
        self.sel = {}
        opts = [("which", "Które pary", ["Najlepsza para genu", "Wszystkie rekomendowane",
                                         "Wszystkie pary"]),
                ("scale", "Skala syntezy", order.SCALES),
                ("purif_primer", "Oczyszczanie starterów", order.PURIF_PRIMER)]
        if has_probe:
            opts += [("dye", "Barwnik sondy (5′)", order.DYES),
                     ("quencher", "Wygaszacz sondy", order.QUENCHERS),
                     ("purif_probe", "Oczyszczanie sondy", order.PURIF_PROBE)]
        grid = ctk.CTkFrame(box, fg_color="transparent")
        grid.pack(fill="x", padx=20, pady=(12, 4))
        for r, (key, label, values) in enumerate(opts):
            ctk.CTkLabel(grid, text=label, font=_font(12), text_color=MUTED, anchor="w").grid(
                row=r, column=0, sticky="w", padx=(0, 14), pady=5)
            if len(values) <= 3:
                w = PillSeg(grid, values=values, font_size=12)
                w.set(values[0])
            else:
                w = ctk.CTkOptionMenu(grid, values=values, width=220, fg_color=CARD2,
                                      button_color=NAVY2, button_hover_color=BRAND_H,
                                      dropdown_fg_color=CARD2, text_color=INK,
                                      command=lambda _v: self._covered(lambda: None))
                w.set(values[0])
            w.grid(row=r, column=1, sticky="w", pady=5)
            self.sel[key] = w
        if has_probe:
            fitwrap(ctk.CTkLabel(box, text="Kody modyfikacji sond różnią się między dostawcami "
                                           "— sprawdź je w formularzu dostawcy.",
                                 font=_font(11), text_color=WARN, anchor="w", justify="left",
                                 wraplength=470)).pack(fill="x", padx=20, pady=(4, 0))
        row = ctk.CTkFrame(box, fg_color="transparent")
        row.pack(fill="x", padx=20, pady=(14, 18))
        primary_button(row, "Zapisz arkusz…", self._ok, width=150).pack(side="right")
        ghost_button(row, "Anuluj", self._close, width=110).pack(side="right", padx=(0, 8))
        self.bind("<Return>", lambda _e=None: self._ok())
        self.bind("<Escape>", lambda _e=None: self._close())
        self.protocol("WM_DELETE_WINDOW", self._close)
        self._show(parent)

    def _ok(self):
        which = {"Najlepsza para genu": "best", "Wszystkie rekomendowane": "recommended",
                 "Wszystkie pary": "all"}
        res = {}
        for k, w in self.sel.items():
            v = w.get()
            res[k] = which.get(v, v) if k == "which" else v
        self.result = res
        self._close()


class ValidationDialog(DialogBase):
    """The options of the validation sheet (which pairs, the curve points, the
    replicates). result = a dict of options or None."""

    WHICH = {"Najlepsza para genu": "best", "Wszystkie rekomendowane": "recommended",
             "Wszystkie pary": "all"}

    def __init__(self, parent):
        super().__init__(parent)
        self.withdraw()
        self.result = None
        self.title(tr("Arkusz walidacji"))
        self.configure(fg_color=BG)
        self.resizable(False, False)
        box = ctk.CTkFrame(self, fg_color=CARD, corner_radius=16, border_width=1,
                           border_color=LINE)
        box.pack(fill="both", expand=True, padx=12, pady=12)
        ctk.CTkLabel(box, text="Arkusz walidacji", font=_font(16, "bold"),
                     text_color=INK, anchor="w").pack(fill="x", padx=20, pady=(18, 2))
        ctk.CTkLabel(box, text="Arkusz Excel do sprawdzenia par w laboratorium: krzywa "
                               "standardowa z formułami (nachylenie, wydajność, R²), kontrole "
                               "NTC i −RT oraz krzywa topnienia z przewidywaną Tm. Wpisujesz "
                               "tylko Cq — arkusz ocenia resztę.", font=_font(12),
                     text_color=MUTED, anchor="w", justify="left",
                     wraplength=470).pack(fill="x", padx=20)
        grid = ctk.CTkFrame(box, fg_color="transparent")
        grid.pack(fill="x", padx=20, pady=(12, 4))
        self.sel = {}
        for r, (key, label, values) in enumerate((
                ("which", "Które pary", list(self.WHICH)),
                ("points", "Punkty krzywej", ["5", "6", "7"]),
                ("reps", "Powtórzenia", ["3", "2"]))):
            ctk.CTkLabel(grid, text=label, font=_font(12), text_color=MUTED, anchor="w").grid(
                row=r, column=0, sticky="w", padx=(0, 14), pady=5)
            w = PillSeg(grid, values=values, font_size=12)
            w.set(values[0])
            w.grid(row=r, column=1, sticky="w", pady=5)
            self.sel[key] = w
        fitwrap(ctk.CTkLabel(box, text="Progi akceptacji (domyślnie wydajność 90–110 %, "
                                       "R² ≥ 0,98) i krotność rozcieńczenia zmienisz w arkuszu "
                                       "„Kryteria”.", font=_font(11), text_color=MUTED,
                             anchor="w", justify="left", wraplength=470)).pack(
            fill="x", padx=20, pady=(4, 0))
        row = ctk.CTkFrame(box, fg_color="transparent")
        row.pack(fill="x", padx=20, pady=(14, 18))
        primary_button(row, "Zapisz arkusz…", self._ok, width=150).pack(side="right")
        ghost_button(row, "Anuluj", self._close, width=110).pack(side="right", padx=(0, 8))
        self.bind("<Return>", lambda _e=None: self._ok())
        self.bind("<Escape>", lambda _e=None: self._close())
        self.protocol("WM_DELETE_WINDOW", self._close)
        self._show(parent)

    def _ok(self):
        self.result = {"which": self.WHICH.get(self.sel["which"].get(), "best"),
                       "points": int(self.sel["points"].get()),
                       "reps": int(self.sel["reps"].get())}
        self._close()


class RefGenesDialog(DialogBase):
    """Candidate reference genes from the literature for an organism
    (hf_refgenes). result = the list of symbols to append or None."""

    def __init__(self, parent, org, panel, have=()):
        super().__init__(parent)
        self.withdraw()
        self.result = None
        from gyracore_primer.assays import refgenes
        en = i18n.LANG == "en"
        self.title(tr("Geny referencyjne"))
        self.configure(fg_color=BG)
        self.resizable(False, False)
        box = ctk.CTkFrame(self, fg_color=CARD, corner_radius=16, border_width=1,
                           border_color=LINE)
        box.pack(fill="both", expand=True, padx=12, pady=12)
        ctk.CTkLabel(box, text="Geny referencyjne", font=_font(16, "bold"),
                     text_color=INK, anchor="w").pack(fill="x", padx=20, pady=(18, 0))
        ctk.CTkLabel(box, text=org.get("name") or "", font=_font(12, "bold"), text_color=MUTED,
                     anchor="w").pack(fill="x", padx=20)
        warn = ctk.CTkFrame(box, fg_color=WARNBG, corner_radius=10)
        warn.pack(fill="x", padx=20, pady=(10, 4))
        ctk.CTkLabel(warn, text=refgenes.WARNING_EN if en else refgenes.WARNING_PL,
                     font=_font(12), text_color=WARN, anchor="w", justify="left",
                     wraplength=500).pack(fill="x", padx=12, pady=8)
        ctk.CTkLabel(box, text=panel["en" if en else "pl"], font=_font(12), text_color=MUTED,
                     anchor="w", justify="left", wraplength=520).pack(fill="x", padx=20,
                                                                       pady=(6, 4))
        lst = ctk.CTkFrame(box, fg_color=CARD2, corner_radius=10)
        lst.pack(fill="x", padx=20, pady=(6, 4))
        lst.grid_columnconfigure(1, weight=1)
        have = {h.upper() for h in have}
        self.boxes = {}
        for r, (sym, dpl, den, cond) in enumerate(panel["genes"]):
            on_list = sym.upper() in have
            cb = ctk.CTkCheckBox(lst, text=sym, font=_font(13, mono=True), width=130,
                                 fg_color=BRAND, hover_color=BRAND_H, text_color=INK,
                                 checkbox_width=20, checkbox_height=20)
            last = r == len(panel["genes"]) - 1
            cb.grid(row=r, column=0, sticky="w", padx=(12, 6),
                    pady=(8 if r == 0 else 3, 8 if last else 3))
            desc = den if en else dpl
            c = refgenes.gene_condition(cond, en)
            if c:
                desc += " — " + (("stable: " if en else "stabilny: ") + c)
            if on_list:
                cb.select()
                cb.configure(state="disabled")
                desc += L(" (już na liście)", " (already on the list)")
            else:
                self.boxes[sym] = cb
            ctk.CTkLabel(lst, text=desc, font=_font(12), text_color=MUTED if on_list else INK,
                         anchor="w", justify="left", wraplength=370).grid(
                row=r, column=1, sticky="w", padx=(0, 12))
        if panel.get("avoid"):
            ctk.CTkLabel(box, text=L("Odradzane w tym źródle: ", "Discouraged by this source: ")
                         + ", ".join(panel["avoid"]), font=_font(12), text_color=BAD,
                         anchor="w", justify="left", wraplength=520).pack(fill="x", padx=20,
                                                                           pady=(4, 0))
        refs = dict(refgenes.REFERENCES)
        src = refs.get(panel["source"], "")
        ctk.CTkLabel(box, text=L("Źródło: ", "Source: ") + panel["source"] + " " + src,
                     font=_font(11), text_color=MUTED, anchor="w", justify="left",
                     wraplength=520).pack(fill="x", padx=20, pady=(6, 0))
        ctk.CTkLabel(box, text=L("Geny referencyjne zaprojektuj tak samo jak badane i sprawdź "
                                 "w laboratorium wydajność każdej pary.",
                                 "Design reference genes the same way as the target genes and "
                                 "check the efficiency of each pair in the lab."),
                     font=_font(11), text_color=MUTED, anchor="w", justify="left",
                     wraplength=520).pack(fill="x", padx=20, pady=(2, 0))
        row = ctk.CTkFrame(box, fg_color="transparent")
        row.pack(fill="x", padx=20, pady=(14, 18))
        self.ok_btn = primary_button(row, "Dodaj zaznaczone", self._ok, width=150)
        self.ok_btn.pack(side="right")
        ghost_button(row, "Anuluj", self._close, width=110).pack(side="right", padx=(0, 8))
        if self.boxes:
            ghost_button(row, "Zaznacz wszystkie", self._all, width=140).pack(side="left")
        else:
            self.ok_btn.configure(state="disabled")
        self.bind("<Return>", lambda _e=None: self._ok())
        self.bind("<Escape>", lambda _e=None: self._close())
        self.protocol("WM_DELETE_WINDOW", self._close)
        self._show(parent)

    def _all(self):
        on = not all(cb.get() for cb in self.boxes.values())
        for cb in self.boxes.values():
            cb.select() if on else cb.deselect()

    def _ok(self):
        self.result = [s for s, cb in self.boxes.items() if cb.get()]
        self._close()


class CustomOrganismDialog(DialogBase):
    """A custom organism from files: a genome (FASTA) + an annotation (GTF/GFF3)
    or a transcriptome (FASTA). result = the organism profile or None."""

    KINDS = ["Genom + adnotacja", "Transkryptom"]
    FASTA_TYPES = [("FASTA", "*.fa *.fasta *.fna *.fa.gz *.fasta.gz *.fna.gz"),
                   ("*", "*")]
    ANN_TYPES = [("GTF / GFF3", "*.gtf *.gff *.gff3 *.gtf.gz *.gff.gz *.gff3.gz"), ("*", "*")]

    def __init__(self, parent, taken_slugs=(), name=""):
        super().__init__(parent)
        self.withdraw()
        self.result = None
        self._app = parent                  # the program window — into the data folder
        self._taken = set(taken_slugs)
        self.title(tr("Własny organizm z plików"))
        self.configure(fg_color=BG)
        self.resizable(False, False)
        box = ctk.CTkFrame(self, fg_color=CARD, corner_radius=16, border_width=1,
                           border_color=LINE)
        box.pack(fill="both", expand=True, padx=12, pady=12)
        ctk.CTkLabel(box, text="Własny organizm z plików", font=_font(16, "bold"),
                     text_color=INK, anchor="w").pack(fill="x", padx=20, pady=(18, 2))
        ctk.CTkLabel(box, text="Dla organizmu spoza NCBI RefSeq albo z inną adnotacją (Ensembl, "
                               "GENCODE, FlyBase, WormBase, własne złożenie genomu). Program "
                               "zbuduje z plików indeks transkryptów i bazy BLAST — dalej "
                               "wszystko działa jak dla organizmów z NCBI.",
                     font=_font(12), text_color=MUTED, anchor="w", justify="left",
                     wraplength=520).pack(fill="x", padx=20)
        g = ctk.CTkFrame(box, fg_color="transparent")
        g.pack(fill="x", padx=20, pady=(12, 0))
        g.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(g, text="Nazwa organizmu", font=_font(12), text_color=MUTED,
                     anchor="w").grid(row=0, column=0, sticky="w", padx=(0, 14), pady=5)
        self.name = ctk.CTkEntry(g, width=340, height=32,
                                 placeholder_text=tr("np. Nothobranchius furzeri"))
        self.name.grid(row=0, column=1, sticky="we", pady=5)
        self.name.bind("<KeyRelease>", lambda _e: self.err.configure(text=""), add="+")
        if name:
            self.name.insert(0, name)
        ctk.CTkLabel(g, text="Wersja genomu / adnotacji", font=_font(12), text_color=MUTED,
                     anchor="w").grid(row=1, column=0, sticky="w", padx=(0, 14), pady=5)
        self.asm = ctk.CTkEntry(g, width=340, height=32,
                                placeholder_text=tr("opcjonalnie, np. GRCz11, Ensembl 113"))
        self.asm.grid(row=1, column=1, sticky="we", pady=5)
        ctk.CTkLabel(g, text="Pliki", font=_font(12), text_color=MUTED, anchor="w").grid(
            row=2, column=0, sticky="w", padx=(0, 14), pady=5)
        self.kind = PillSeg(g, values=self.KINDS, font_size=12,
                            command=lambda _v: self._kind_changed())
        self.kind.set(self.KINDS[0])
        self.kind.grid(row=2, column=1, sticky="w", pady=5)
        # the file fields — both versions ready, one visible (switched under the cover)
        self.files_box = ctk.CTkFrame(box, fg_color="transparent")
        self.files_box.pack(fill="x", padx=20)
        self.f_genome = self._file_row(self.files_box, "Genom (FASTA)", self.FASTA_TYPES)
        self.f_ann = self._file_row(self.files_box, "Adnotacja (GTF / GFF3)", self.ANN_TYPES)
        self.f_tx = self._file_row(self.files_box, "Transkrypty (FASTA)", self.FASTA_TYPES)
        kc = ctk.CTkFrame(box, fg_color="transparent")
        kc.pack(fill="x", padx=20, pady=(10, 0))
        self.keep = ctk.CTkCheckBox(kc, text="Zachowaj kopię plików", fg_color=BRAND,
                                    hover_color=BRAND_H, text_color=INK)
        self.keep.select()
        self.keep.pack(side="left")
        ctk.CTkLabel(kc, text="w folderze programu — do odtworzenia danych (adnotacja: zawsze)",
                     font=_font(11), text_color=MUTED).pack(side="left", padx=10)
        ki = ctk.CTkFrame(box, fg_color="transparent")
        ki.pack(fill="x", padx=20, pady=(6, 0))
        self.intronless = ctk.CTkCheckBox(ki, text="Organizm bez intronów", fg_color=BRAND,
                                          hover_color=BRAND_H, text_color=INK)
        self.intronless.pack(side="left")
        ctk.CTkLabel(ki, text="bakterie, archeony, większość wirusów — pary bez złącza",
                     font=_font(11), text_color=MUTED).pack(side="left", padx=10)
        self.hint = ctk.CTkLabel(box, text="", font=_font(11), text_color=MUTED, anchor="w",
                                 justify="left", wraplength=520)
        self.hint.pack(fill="x", padx=20, pady=(6, 0))
        self.err = ctk.CTkLabel(box, text="", font=_font(12), text_color=BAD, anchor="w",
                                justify="left", wraplength=520)
        self.err.pack(fill="x", padx=20, pady=(4, 0))
        row = ctk.CTkFrame(box, fg_color="transparent")
        row.pack(fill="x", padx=20, pady=(12, 18))
        primary_button(row, "Dodaj organizm", self._ok, width=160).pack(side="right")
        ghost_button(row, "Anuluj", self._close, width=110).pack(side="right", padx=(0, 8))
        self._kind_changed(now=True)
        self.bind("<Return>", lambda _e=None: self._ok())
        self.bind("<Escape>", lambda _e=None: self._close())
        self.protocol("WM_DELETE_WINDOW", self._close)
        self._show(parent)
        self.after(60, lambda: self.name.focus_set())

    def _file_row(self, parent, label, types):
        fr = ctk.CTkFrame(parent, fg_color="transparent")
        ctk.CTkLabel(fr, text=label, font=_font(12), text_color=MUTED, anchor="w").pack(
            fill="x", pady=(6, 0))
        r = ctk.CTkFrame(fr, fg_color="transparent")
        r.pack(fill="x")
        e = ctk.CTkEntry(r, height=32, width=420,
                         placeholder_text=tr("ścieżka do pliku albo adres http(s)/ftp"))
        e.pack(side="left", fill="x", expand=True)

        def pick():
            fn = filedialog.askopenfilename(parent=self, title=tr(label), filetypes=types)
            if fn:
                e.delete(0, "end")
                e.insert(0, fn)
                self.err.configure(text="")
        ghost_button(r, "Wybierz plik…", pick, width=120).pack(side="left", padx=(6, 0))
        fr.entry = e
        return fr

    #: addresses the program will download a file from instead of looking for it on disk
    URL_RE = re.compile(r"^(https?|ftp)://", re.I)

    def _fetch_urls(self, files):
        """Turns the addresses in the file fields into downloaded files; returns the
        new paths.

        That way a custom organism can be added from disk just as easily as from
        a link to a genome and an annotation (Ensembl, GENCODE, a server of your
        own). The download runs in a thread, the window does not freeze, and the
        file lands in the program's data folder — where the rest of that
        organism's data is.
        """
        from gyracore_primer.data import datasets as ds
        import threading as _th
        urls = {k: v for k, v in files.items() if self.URL_RE.match(v or "")}
        if not urls:
            return files
        folder = os.path.join(self._app._default_data(), "downloads")
        out, err = dict(files), []
        done = _th.Event()

        def work():
            try:
                for k, url in urls.items():
                    nazwa = os.path.basename(url.split("?")[0]) or f"{k}.dat"
                    cel = os.path.join(folder, nazwa)
                    self.after(0, lambda n=nazwa: self.err.configure(
                        text=tr("Pobieram: ") + n, text_color=MUTED))
                    out[k] = ds.download(url, cel)
            except Exception as e:                           # noqa: BLE001
                err.append(f"{type(e).__name__}: {e}")
            finally:
                done.set()
        _th.Thread(target=work, daemon=True).start()
        while not done.is_set():                 # the window is alive: it redraws itself and responds
            try:
                self.update()
            except tk.TclError:
                break
            time.sleep(0.05)
        if err:
            raise OSError(tr("Nie udało się pobrać: ") + err[0])
        try:
            self.err.configure(text="")      # po pobraniu okno nie zostaje z „Pobieram…”
        except tk.TclError:
            pass
        return out

    def _kind_changed(self, now=False):
        def apply():
            tx = self.kind.get() == self.KINDS[1]
            for w in (self.f_genome, self.f_ann, self.f_tx):
                w.pack_forget()
            for w in ((self.f_tx,) if tx else (self.f_genome, self.f_ann)):
                w.pack(fill="x")
            self.hint.configure(text=tr(
                "Transkryptom (np. Ensembl cDNA, Trinity): gen rozpoznawany z nagłówków "
                "(gene:…, gene_symbol:…, gene=…, Trinity …_g1_i1). Bez genomu nie ma granic "
                "egzonów — startery nie będą chronione przed gDNA (DNaza i kontrola −RT "
                "obowiązkowo), a strategia „wariant główny” wymaga złączy — użyj "
                "pan-izoformowej." if tx else
                "Nazwy sekwencji w adnotacji muszą odpowiadać nagłówkom genomu (np. 1 / chr1) "
                "— pliki z tego samego złożenia i wydania. Pliki mogą być spakowane (.gz). "
                "Duży genom: budowa trwa kilkanaście minut."))
        if now:
            apply()
        else:
            self._covered(apply)            # called from PillSeg — already under the window's cover

    def _ok(self):
        from gyracore_primer.data import custom as hf_custom
        name = self.name.get().strip()
        tx = self.kind.get() == self.KINDS[1]
        files = ({"transcripts": self.f_tx.entry.get().strip()} if tx else
                 {"genome": self.f_genome.entry.get().strip(),
                  "annotation": self.f_ann.entry.get().strip()})
        try:
            if not name:
                raise ValueError(tr("Podaj nazwę organizmu."))
            files = self._fetch_urls(files)      # adres → pobrany plik
            for k, v in files.items():
                if not v or not os.path.isfile(v):
                    raise ValueError(tr("Wskaż istniejący plik: ") + {
                        "genome": tr("genom (FASTA)"), "annotation": tr("adnotacja (GTF / GFF3)"),
                        "transcripts": tr("transkrypty (FASTA)")}[k])
            for k in ("genome", "transcripts"):
                if files.get(k):
                    with hf_custom._open(files[k]) as fh:
                        first = fh.readline()
                    if not first.startswith(">"):
                        raise ValueError(tr("To nie jest plik FASTA (brak „>” w pierwszej "
                                            "linii): ") + os.path.basename(files[k]))
            if files.get("annotation"):
                hf_custom.detect_format(files["annotation"])
            prof = hf_custom.make_profile(name, "transcriptome" if tx else "genome", files,
                                          assembly_name=self.asm.get().strip(),
                                          keep_copy=bool(self.keep.get()),
                                          intronless=bool(self.intronless.get()))
        except (ValueError, OSError) as e:
            self.err.configure(text=tr(str(e)))
            return
        if prof["slug"] in self._taken:
            self.err.configure(text=tr("Ta wersja tego organizmu jest już na liście "
                                       "„Moje organizmy” — usuń ją albo podaj inną wersję."))
            return
        self.result = prof
        self._close()


class OrganismsDialog(DialogBase):
    """\"My organisms\": a compact list of species (with a search) and the data
    versions of the chosen species — the downloaded ones and those available on
    the NCBI server."""

    W, H = 1040, 660

    def __init__(self, app, sel=None):
        super().__init__(app)
        self.withdraw()
        self.app = app
        self.sel = sel or organisms.species_key(app._org())
        self.title(tr("Moje organizmy"))
        self.configure(fg_color=BG)
        fit_minsize(self, 900, 560, over=app)
        box = ctk.CTkFrame(self, fg_color=CARD, corner_radius=16, border_width=1,
                           border_color=LINE)
        box.pack(fill="both", expand=True, padx=12, pady=12)
        self.box = box
        self._panel_covers = []
        box.grid_columnconfigure(1, weight=1)
        box.grid_rowconfigure(2, weight=1)
        hd = ctk.CTkFrame(box, fg_color="transparent")
        hd.grid(row=0, column=0, columnspan=2, sticky="ew", padx=18, pady=(16, 4))
        ctk.CTkLabel(hd, text="Moje organizmy", font=_font(18, "bold"), text_color=INK).pack(
            side="left")
        ghost_button(hd, "Dodaj własny organizm z plików…", self._add_custom,
                     width=250).pack(side="right")
        self.ens_btn = ghost_button(hd, "Dodaj z Ensembl", lambda: self._add_ncbi(True),
                                    width=130)
        self.ens_btn.pack(side="right", padx=(6, 10))
        self.ncbi_btn = ghost_button(hd, "Dodaj z NCBI", self._add_ncbi, width=120)
        self.ncbi_btn.pack(side="right", padx=(6, 0))
        self.ncbi_entry = ctk.CTkEntry(hd, width=240, height=32,
                                       placeholder_text=tr("nazwa łacińska albo taxid"))
        self.ncbi_entry.pack(side="right")
        self.ncbi_entry.bind("<Return>", lambda _e: self._add_ncbi())
        sr = ctk.CTkFrame(box, fg_color="transparent")
        sr.grid(row=1, column=0, sticky="ew", padx=(18, 8), pady=(6, 6))
        self.search = ctk.CTkEntry(sr, height=32, placeholder_text=tr("Szukaj…"))
        self.search.pack(fill="x")
        self.search.bind("<KeyRelease>", lambda _e: self._search_changed())
        self.msg = ctk.CTkLabel(box, text="", font=_font(12), text_color=MUTED, anchor="w")
        self.msg.grid(row=1, column=1, sticky="ew", padx=(8, 18))
        self.lst = ctk.CTkScrollableFrame(box, width=290, fg_color=CARD2, corner_radius=12)
        self.lst.grid(row=2, column=0, sticky="nsw", padx=(18, 8), pady=(0, 8))
        self.det = ctk.CTkScrollableFrame(box, fg_color="transparent")
        self.det.grid(row=2, column=1, sticky="nsew", padx=(8, 12), pady=(0, 8))
        ft = ctk.CTkFrame(box, fg_color="transparent")
        ft.grid(row=3, column=0, columnspan=2, sticky="ew", padx=18, pady=(4, 16))
        primary_button(ft, "Zamknij", self._close, width=120).pack(side="right")
        fitwrap(ctk.CTkLabel(ft, text="Każda wersja danych ma własny folder (data/organisms/"
                                      "<gatunek>/<wersja>) — nowa nigdy nie nadpisuje starej. "
                                      "Projekt i raport zapisują, na której wersji powstały "
                                      "startery.", font=_font(11), text_color=MUTED,
                             anchor="w", justify="left", wraplength=600)).pack(
            side="left", fill="x", expand=True)
        self._last_q = ""
        self._refresh()
        self.bind("<Escape>", lambda _e=None: self._close())
        self.protocol("WM_DELETE_WINDOW", self._close)
        sc = _wscale(app)
        self._show(app, size=(int(self.W * sc), int(self.H * sc)))
        self._fetch_selected()

    # ── dane ────────────────────────────────────────────────────────────────
    def _groups(self):
        q = self.search.get().strip().lower()
        out = []
        for key, grp in self.app._species_groups().items():
            o = grp[0]
            hay = " ".join(str(x) for x in (o["name"], o.get("common", ""), o.get("taxid", ""),
                                            o.get("source", ""))).lower()
            if q and q not in hay:
                continue
            out.append((key, grp))
        cur = organisms.species_key(self.app._org())
        out.sort(key=lambda kg: (kg[0] != cur, kg[1][0]["name"].lower()))
        return out

    def _search_changed(self):
        q = self.search.get().strip().lower()
        if q == self._last_q:
            return
        self._last_q = q
        self._busy(self._render_list, "lst")

    def _refresh(self):
        self._render_list()
        self._render_detail()

    # ── the list of species ────────────────────────────────────────────────
    def _render_list(self):
        for w in self.lst.winfo_children():
            w.destroy()
        groups = self._groups()
        if not groups:
            ctk.CTkLabel(self.lst, text=tr("Brak organizmów pasujących do wyszukiwania."),
                         font=_font(12), text_color=MUTED, wraplength=250,
                         justify="left").pack(anchor="w", padx=10, pady=10)
            return
        cur = organisms.species_key(self.app._org())
        for key, grp in groups:
            o = grp[0]
            on = key == self.sel
            r = ctk.CTkFrame(self.lst, fg_color=NAVY2 if on else "transparent",
                             corner_radius=10, border_width=1 if on else 0, border_color=BRAND)
            r.pack(fill="x", pady=2, padx=2)
            n = len(grp)
            srcs = []
            for v in grp:
                t_ = {"custom": L("własne pliki", "own files"), "ensembl": "Ensembl"}.get(
                    v.get("source"), "NCBI RefSeq")
                if t_ not in srcs:
                    srcs.append(t_)
            sub = " + ".join(srcs) + " · " + (L(f"{n} wersja" if n == 1 else
                                               (f"{n} wersje" if n < 5 else f"{n} wersji"),
                                               f"{n} version" + ("" if n == 1 else "s")))
            if key == cur:
                sub += " · " + L("domyślne", "default")
            a = ctk.CTkLabel(r, text=o["name"], font=_font(13, "bold"), text_color=INK,
                             anchor="w")
            a.pack(fill="x", padx=10, pady=(6, 0))
            b = ctk.CTkLabel(r, text=sub, font=_font(11), text_color=OK if key == cur else MUTED,
                             anchor="w")
            b.pack(fill="x", padx=10, pady=(0, 6))
            for w in (r, a, b):
                w.bind("<Button-1>", lambda _e, k=key: self._select(k))
                w.configure(cursor="hand2")

    def _select(self, key):
        if key == self.sel:
            return
        self.sel = key

        def apply():
            self._refresh()
            self.det._parent_canvas.yview_moveto(0)
        self._busy(apply, "both")
        self._fetch_selected()

    def _sources(self, grp):
        """One profile per server source in the group (NCBI, Ensembl)."""
        out = {}
        for v in grp:
            s_ = v.get("source") or "ncbi"
            if s_ != "custom" and s_ not in out:
                out[s_] = v
        return out

    def _fetch_selected(self, force=False):
        grp = self.app._species_groups().get(self.sel) or []
        for o in self._sources(grp).values():
            self.app._check_updates(o, force=force)

    # ── wersje gatunku ──────────────────────────────────────────────────────
    def _render_detail(self):
        for w in self.det.winfo_children():
            w.destroy()
        grp = self.app._species_groups().get(self.sel)
        if not grp:
            ctk.CTkLabel(self.det, text=tr("Wybierz organizm z listy po lewej."),
                         font=_font(13), text_color=MUTED).pack(anchor="w", padx=8, pady=12)
            return
        o = grp[0]
        app = self.app
        cur_key = app._org_key()
        custom = o.get("source") == "custom"
        builtin = app._is_builtin(o)
        pre = {t: L(pl, en) for _n, t, pl, en in organisms.PRESETS}
        common = pre.get(int(o.get("taxid") or 0)) or o.get("common") or ""
        ctk.CTkLabel(self.det, text=o["name"] + (f"  ({common})" if common else ""),
                     font=_font(18, "bold"), text_color=INK, anchor="w").pack(fill="x", padx=6)
        srcs_txt = " + ".join(dict.fromkeys(
            {"ensembl": "Ensembl", "custom": L("własne pliki", "own files")}.get(
                v.get("source"), "NCBI RefSeq") for v in grp))
        ctk.CTkLabel(self.det, text=(L("własny organizm z plików", "own organism from files")
                                     if custom else srcs_txt + (f" · taxid {o.get('taxid')}"
                                                                if o.get("taxid") else "")),
                     font=_font(12), text_color=MUTED, anchor="w").pack(fill="x", padx=6,
                                                                       pady=(0, 8))
        self._render_assets(grp)
        self._section(L("Wersje danych na tym komputerze", "Data versions on this computer"))
        mine = set()
        for v in app._sorted_versions(grp):
            mine.add(v.get("slug"))
            state, size, folder = app._version_state(v)
            is_cur = app._org_key(v) == cur_key
            r = ctk.CTkFrame(self.det, fg_color=CARD2, corner_radius=10)
            r.pack(fill="x", pady=3, padx=4)
            r.grid_columnconfigure(0, weight=1)
            ctk.CTkLabel(r, text=organisms.version_label(v), font=_font(13, "bold"),
                         text_color=INK, anchor="w").grid(row=0, column=0, sticky="w",
                                                          padx=12, pady=(8, 0))
            st_txt, st_col = {
                "complete": (L("dane kompletne", "data complete"), OK),
                "partial": (L("dane niepełne — uzupełnij", "data incomplete — complete them"),
                            WARN),
                "none": (L("jeszcze nie pobrano", "not downloaded yet"), MUTED)}[state]
            if size:
                st_txt += " · " + _fmt_size(size)
            ctk.CTkLabel(r, text=st_txt, font=_font(11), text_color=st_col, anchor="w").grid(
                row=1, column=0, sticky="w", padx=12)
            fitwrap(ctk.CTkLabel(r, text=folder or "", font=_font(10, mono=True),
                                 text_color=MUTED, anchor="w", justify="left",
                                 wraplength=300)).grid(row=2, column=0, sticky="we", padx=12,
                                                       pady=(0, 8))
            bt = ctk.CTkFrame(r, fg_color="transparent")
            bt.grid(row=0, column=1, rowspan=3, sticky="e", padx=10)
            if is_cur:
                Pill(bt, L("domyślne", "default"), "ok").pack(side="left", padx=4)
            else:
                ghost_button(bt, "Ustaw domyślne", lambda v=v: self._use(v),
                             width=130).pack(side="left", padx=3)
            if state != "complete":
                ghost_button(bt, "Zbuduj" if custom else "Pobierz",
                             lambda v=v: self._download(v), width=86).pack(side="left", padx=3)
            if builtin:
                # a built-in organism: only the downloaded data can be removed, not the
                # organism itself
                if state != "none":
                    d = ghost_button(bt, "Usuń dane", lambda v=v: self._delete(v, True),
                                     width=96, text_color=BAD)
                    d.pack(side="left", padx=3)
                    if is_cur:
                        d.configure(state="disabled")
            else:
                d = ghost_button(bt, "Usuń", lambda v=v: self._delete(v), width=70,
                                 text_color=BAD)
                d.pack(side="left", padx=3)
                if is_cur:
                    d.configure(state="disabled")
        if custom:
            ghost_button(self.det, "Dodaj nową wersję z plików…",
                         lambda: self._add_custom(o["name"]), width=230).pack(
                anchor="w", padx=4, pady=(6, 0))
        else:
            srcs = self._sources(grp)
            for so in srcs.values():
                self._render_server(so, mine)
            if "ensembl" not in srcs:
                r_ = ctk.CTkFrame(self.det, fg_color="transparent")
                r_.pack(fill="x", padx=4, pady=(10, 0))
                ghost_button(r_, "Szukaj tego organizmu w Ensembl",
                             lambda: self._search_ensembl(o["name"]), width=250).pack(side="left")
                ctk.CTkLabel(r_, text=tr("inna adnotacja (np. Ensembl canonical) i jej wydania"),
                             font=_font(11), text_color=MUTED).pack(side="left", padx=10)
        row = ctk.CTkFrame(self.det, fg_color="transparent")
        row.pack(fill="x", pady=(18, 6), padx=4)
        if builtin:
            fitwrap(ctk.CTkLabel(row, text=tr("Organizm wbudowany — usunąć można tylko pobrane "
                                              "dane jego wersji."), font=_font(11),
                                 text_color=MUTED, anchor="w", justify="left",
                                 wraplength=400)).pack(side="left", fill="x", expand=True)
            return
        db = ghost_button(row, "Usuń organizm (wszystkie wersje)",
                          lambda: self._delete_species(grp), width=250, text_color=BAD)
        db.pack(side="left")
        if any(app._org_key(v) == cur_key for v in grp):
            db.configure(state="disabled")
            ctk.CTkLabel(row, text=tr("organizm domyślny — najpierw ustaw inny"),
                         font=_font(11), text_color=MUTED).pack(side="left", padx=10)

    # ── the parts of the data: set, index, BLAST databases ─────────────────
    def _asset_row(self, label, value, color=MUTED, buttons=()):
        """A row for a part: the name, the description below it, the buttons on the
        right. The names of databases and releases are sometimes long — hence
        two lines rather than columns."""
        r = ctk.CTkFrame(self.det, fg_color=CARD2, corner_radius=10)
        r.pack(fill="x", pady=2, padx=4)
        r.grid_columnconfigure(0, weight=1)
        fitwrap(ctk.CTkLabel(r, text=label, font=_font(12, "bold"), text_color=INK,
                             anchor="w", justify="left", wraplength=380)).grid(
            row=0, column=0, sticky="we", padx=12, pady=(8, 0))
        fitwrap(ctk.CTkLabel(r, text=value, font=_font(11), text_color=color, anchor="w",
                             justify="left", wraplength=380)).grid(
            row=1, column=0, sticky="we", padx=12, pady=(0, 8))
        if buttons:
            # height=1: an empty CTkFrame is 200 px by default and would stretch the row
            bt = ctk.CTkFrame(r, fg_color="transparent", height=1)
            bt.grid(row=0, column=1, rowspan=2, sticky="e", padx=10)
            for text, cmd, width, state in buttons:
                b = ghost_button(bt, text, cmd, width=width)
                b.pack(side="left", padx=3)
                if state != "normal":
                    b.configure(state="disabled")
        return r

    def _from_version(self, grp, path):
        """\"from version ...\" or \"from outside this organism's folders\" — so that
        it is visible whether the parts come from one release."""
        v = self.app._version_of_path(grp, path)
        return (organisms.version_label(v) if v else
                L("plik spoza folderów tego organizmu", "a file outside this organism's folders"))

    def _render_assets(self, grp):
        app = self.app
        act = app._active_version(grp)
        cur = app._org_defaults(grp)
        saved = app._org_defaults(grp, resolve=False)
        cand = app._org_candidates(grp)
        self._section(L("Ustawione dla tego organizmu", "Set for this organism"))
        fitwrap(ctk.CTkLabel(self.det, text=L(
            "Tym policzą narzędzia po wybraniu tego organizmu. Ustawienia należą do "
            "wersji domyślnej: ",
            "This is what the tools will compute with once you choose this organism. "
            "The settings belong to the default version: ") + organisms.version_label(act),
            font=_font(11), text_color=MUTED, anchor="w", justify="left",
            wraplength=560)).pack(fill="x", padx=6, pady=(0, 4))
        vers = []
        for key in organisms.ASSETS:
            why = organisms.asset_reason(act, key)
            path = (cur.get(key) or "").strip()
            exists = (os.path.isfile(path) if key == "local_index"
                      else datasets.blast_db_exists(path)) if path else False
            if why:
                val, col, btns = L("niedostępna: ", "not available: ") + tr(why), MUTED, ()
            elif not path:
                val, col = L("nie ustawiono", "not set"), WARN
                btns = ()
            else:
                v_ = self._from_version(grp, path)
                vers.append(v_)
                val = os.path.basename(path) + "  ·  " + v_ + (
                    "" if exists else "  ·  " + L("NIE MA TEGO PLIKU", "THIS FILE IS MISSING"))
                if not (saved.get(key) or "").strip():
                    val += "  ·  " + L("znalezione w folderze wersji",
                                       "found in the version's folder")
                col = MUTED if exists else BAD
                btns = (((L("Wyczyść", "Clear"), lambda k=key: self._set_asset(grp, k, ""),
                          90, "normal"),) if (saved.get(key) or "").strip() else ())
            self._asset_row(tr(organisms.ASSET_LABELS[key]), val, col, btns)
        if len(set(vers)) > 1:
            fitwrap(ctk.CTkLabel(self.det, text=tr(
                "Składniki pochodzą z różnych wydań danych — tak też zostanie to zapisane "
                "w projekcie i w raporcie. Jeśli to nie było zamierzone, ustaw wszystko "
                "z jednej wersji przyciskiem „Ustaw domyślne” przy tej wersji."),
                font=_font(11), text_color=WARN, anchor="w", justify="left",
                wraplength=560)).pack(fill="x", padx=6, pady=(4, 0))

        self._section(L("Indeks sekwencji — do wyboru", "Sequence index — to choose"))
        self._candidates(grp, cand["local_index"], cur, [("local_index", "Ustaw domyślny", 140)],
                         L("Nie ma żadnego indeksu — pobierz dane którejś wersji poniżej.",
                           "There is no index — download the data of one of the versions "
                           "below."))

        self._section(L("Bazy BLAST — do wyboru", "BLAST databases — to choose"))
        gwhy = organisms.asset_reason(act, "genome_db")
        rows = cand["blast_db"] + cand["genome_db"] + cand["other"]
        rows.sort(key=lambda c: c["path"])
        self._candidates(grp, rows, cur,
                         [("blast_db", "Ustaw jako RNA", 130),
                          ("genome_db", "Ustaw jako genomową", 170)],
                         L("Nie ma żadnej bazy BLAST — zbuduj ją na stronie „Dane i bazy” "
                           "albo pobierz dane wersji poniżej.",
                           "There is no BLAST database — build one on the “Data and "
                           "databases” page or download a version's data below."),
                         disabled={"genome_db": gwhy})
        if gwhy:
            fitwrap(ctk.CTkLabel(self.det, text=L("Baza genomowa: ", "Genome database: ")
                                 + tr(gwhy), font=_font(11), text_color=MUTED, anchor="w",
                                 justify="left", wraplength=560)).pack(fill="x", padx=6,
                                                                       pady=(4, 0))

    def _candidates(self, grp, items, cur, actions, empty, disabled=None):
        disabled = disabled or {}
        if not items:
            fitwrap(ctk.CTkLabel(self.det, text=tr(empty), font=_font(12), text_color=MUTED,
                                 anchor="w", justify="left", wraplength=560)).pack(
                fill="x", padx=8, pady=(0, 2))
            return
        for c in items:
            path, v = c["path"], c["version"]
            used = [k for k, _t, _w in actions
                    if os.path.normpath((cur.get(k) or "x")) == os.path.normpath(path)]
            btns = []
            for key, text, width in actions:
                if key in used:
                    continue
                btns.append((text, lambda k=key, p=path: self._set_asset(grp, k, p), width,
                             "disabled" if disabled.get(key) else "normal"))
            label = os.path.basename(path)
            val = organisms.version_label(v) + (f"  ·  {c['size_mb']:.0f} MB"
                                                if c.get("size_mb") else "")
            if used:
                val += "  ·  " + L("ustawione jako: ", "set as: ") + ", ".join(
                    tr(organisms.ASSET_LABELS[k]) for k in used)
            self._asset_row(label, val, OK if used else MUTED, btns)

    def _set_asset(self, grp, key, path):
        self.app._set_org_default(grp, key, path)
        self._busy(self._render_detail, "det")

    def _section(self, text, right=None):
        r = ctk.CTkFrame(self.det, fg_color="transparent")
        r.pack(fill="x", padx=4, pady=(12, 4))
        ctk.CTkLabel(r, text=text, font=_font(13, "bold"), text_color=INK).pack(side="left")
        if right:
            right(r)
        return r

    def _render_server(self, o, mine):
        app = self.app
        ens = o.get("source") == "ensembl"
        vers = app._server_versions.get(app._vkey(o))
        self._section(L("Wydania w Ensembl (do pobrania)", "Releases in Ensembl (to download)")
                      if ens else L("Wydania w NCBI RefSeq (do pobrania)",
                                    "Releases in NCBI RefSeq (to download)"),
                      right=lambda r: ghost_button(r, "Sprawdź ponownie", self._recheck,
                                                   width=140).pack(side="right"))
        if vers is None or vers == "loading":
            ctk.CTkLabel(self.det, text=tr("Sprawdzam wydania w Ensembl…" if ens else
                                           "Sprawdzam wydania adnotacji w NCBI…"),
                         font=_font(12), text_color=MUTED, anchor="w").pack(fill="x", padx=8)
            return
        if vers == "error" or not vers:
            fitwrap(ctk.CTkLabel(self.det, text=tr(
                "Nie udało się pobrać listy wydań z serwera (brak sieci?) — pobrane wersje "
                "działają normalnie."), font=_font(12), text_color=WARN, anchor="w",
                justify="left", wraplength=500)).pack(fill="x", padx=8)
            return
        new = [v for v in vers if v.get("slug") not in mine]
        if not new:
            ctk.CTkLabel(self.det, text=tr("Masz wszystkie wydania dostępne w Ensembl." if ens
                                           else "Masz wszystkie wydania dostępne w NCBI."),
                         font=_font(12), text_color=OK, anchor="w").pack(fill="x", padx=8)
            self._older_button(o, ens)
            return
        mine_asm = {v.get("assembly") for v in self.app._species_groups().get(self.sel, [])
                    if v.get("source") == o.get("source")}
        newest = set()
        for v in vers:                        # the newest release of every genome assembly
            if not any(x.get("assembly") == v.get("assembly") and organisms.newer_than(x, v)
                       for x in vers):
                newest.add(v.get("slug"))
        new.sort(key=lambda v: (v.get("assembly") in mine_asm, organisms._rel_sort(v)),
                 reverse=True)
        for v in new:
            r = ctk.CTkFrame(self.det, fg_color="transparent", border_width=1,
                             border_color=LINE, corner_radius=10)
            r.pack(fill="x", pady=3, padx=4)
            r.grid_columnconfigure(0, weight=1)
            ctk.CTkLabel(r, text=organisms.version_label(v), font=_font(13),
                         text_color=INK, anchor="w").grid(row=0, column=0, sticky="w",
                                                          padx=12, pady=(8, 0))
            ctk.CTkLabel(r, text=(f"{v.get('assembly', '')} · {v.get('release')}" if ens else
                                  f"{v.get('assembly', '')} · NCBI RefSeq {v.get('release')}"),
                         font=_font(11), text_color=MUTED, anchor="w").grid(
                row=1, column=0, sticky="w", padx=12, pady=(0, 8))
            # the markings below the name (they do not cover it when there are several)
            other_asm = bool(mine_asm) and v.get("assembly") not in mine_asm
            pills = ([(L("najnowsze", "newest"), "info")]
                     if v.get("slug") in newest and not other_asm else [])
            if other_asm:
                pills.append((L("inne złożenie genomu", "other genome assembly"), "warn"))
            if str(v.get("release", "")).startswith("AR"):
                pills.append((L("starsze wydanie", "older release"), "info"))
            if pills:
                pf = ctk.CTkFrame(r, fg_color="transparent")
                pf.grid(row=2, column=0, sticky="w", padx=10, pady=(0, 8))
                for txt, kind in pills:
                    Pill(pf, txt, kind).pack(side="left", padx=2)
            bt = ctk.CTkFrame(r, fg_color="transparent")
            bt.grid(row=0, column=1, rowspan=3, sticky="e", padx=10)
            ghost_button(bt, "Pobierz", lambda v=v: self._download(v), width=86).pack(
                side="left")
        self._older_button(o, ens)

    def _older_button(self, o, ens):
        """Older, numbered RefSeq releases (e.g. AR109) — on request, because
        reading them takes longer (each is a separate directory on the
        server)."""
        if ens or self.app._vkey(o) in self.app._old_loaded:
            return
        r_ = ctk.CTkFrame(self.det, fg_color="transparent")
        r_.pack(fill="x", padx=4, pady=(6, 0))
        ghost_button(r_, "Pokaż starsze wydania", lambda: self._show_older(o),
                     width=190).pack(side="left")
        ctk.CTkLabel(r_, text=tr("numerowane wydania sprzed 2023 (np. AR109) — sprawdzanie "
                                 "trwa dłużej"), font=_font(11), text_color=MUTED).pack(
            side="left", padx=10)

    def _show_older(self, o):
        self.app._check_updates(o, force=True, old=True)
        self._busy(self._render_detail, "det")

    # ── wczytywanie w panelach (okno zostaje widoczne) ──────────────────────
    def _busy(self, fn, which="det", wait_app=False):
        """fn() under the "Loading..." cover over the list and/or the version panel
        only — the header and the rest of the window stay. wait_app: first wait
        until the program window finishes its own change (its own cover)."""
        if self._panel_covers:
            if not wait_app:
                fn()
                return
        targets = {"det": [self.det], "lst": [self.lst],
                   "both": [self.lst, self.det]}[which]
        made = []
        for t in targets:
            outer = getattr(t, "_parent_frame", t)
            try:
                cv = ctk.CTkFrame(self.box, fg_color=CARD2 if t is self.lst else CARD,
                                  corner_radius=12)
                inner = ctk.CTkFrame(cv, fg_color="transparent")
                inner.place(relx=0.5, rely=0.45, anchor="center")
                bg = (CARD2 if t is self.lst else CARD)
                c = tk.Canvas(inner, width=30, height=30, highlightthickness=0, bd=0,
                              bg=bg[1] if isinstance(bg, (tuple, list)) else bg)
                c.pack()
                c.create_oval(4, 4, 26, 26, outline="#30274F", width=3)
                arc = c.create_arc(4, 4, 26, 26, start=90, extent=100, style="arc",
                                   outline="#9B7BFF", width=3)
                ctk.CTkLabel(inner, text=tr("Wczytywanie…"), font=_font(12),
                             text_color=MUTED).pack(pady=(6, 0))
                cv.place(in_=outer, relx=0, rely=0, relwidth=1, relheight=1)
                cv.lift()
                made.append(cv)
                self._spin(c, arc, cv)
            except tk.TclError:
                pass
        self._panel_covers.extend(made)
        app = self.app

        def run(tries=150):
            if wait_app and tries > 0 and (getattr(app, "_pcover", None) is not None
                                           or getattr(app, "_in_covered", False)):
                self.after(80, lambda: run(tries - 1))
                return
            try:
                fn()
                self.update_idletasks()
            except tk.TclError:
                pass
            self.after(150, drop)

        def drop():
            for cv in made:
                try:
                    cv.destroy()
                except tk.TclError:
                    pass
                if cv in self._panel_covers:
                    self._panel_covers.remove(cv)
        self.after(60 if not wait_app else 120, run)

    def _spin(self, c, arc, cv, ang=90):
        try:
            if not cv.winfo_exists():
                return
            c.itemconfigure(arc, start=ang)
        except tk.TclError:
            return
        self.after(40, lambda: self._spin(c, arc, cv, (ang - 12) % 360))

    # ── akcje ───────────────────────────────────────────────────────────────
    def _after_app(self, fn):
        """An action in the program window after the organisms window closes."""
        app = self.app
        self._close()
        app.after(50, fn)

    def _use(self, v):
        # the program window switches the version under its own cover; this window stays
        # visible,
        # and only the list and the version panel load — once, after the change in the
        # program
        same = organisms.species_key(v) == organisms.species_key(self.app._org())
        self.app._select_my_org(v, refresh_dialog=False)
        if same:                        # the organism list does not change — only the version panel
            self._busy(self._render_detail, "det", wait_app=True)
        else:
            self._busy(self._refresh, "both", wait_app=True)

    def _download(self, v):
        self._after_app(lambda: self.app._download_version(v))

    def _delete(self, v, keep_entry=False):
        if self.app._delete_my_org(v, parent=self, keep_entry=keep_entry):
            self._busy(self._refresh, "both")
        self._grab()

    def _delete_species(self, grp):
        if self.app._delete_species(grp, parent=self):
            self.sel = organisms.species_key(self.app._org())
            self._busy(self._refresh, "both")
        self._grab()

    def _recheck(self):
        self._fetch_selected(force=True)
        self._busy(self._render_detail, "det")

    def _search_ensembl(self, name):
        self.msg.configure(text=tr("Szukam w Ensembl…"), text_color=MUTED)

        def done(prof, err):
            if not self.winfo_exists():
                return
            if prof is None:
                self.msg.configure(text=tr(err or "?")[:160], text_color=BAD)
                return
            self.msg.configure(text=L("Dodano z Ensembl: ", "Added from Ensembl: ")
                               + tr(organisms.version_label(prof)), text_color=OK)
            self.sel = organisms.species_key(prof)
            self._busy(self._refresh, "both")
            self._fetch_selected()
        self.app._add_ensembl_organism(name, done)

    def _add_custom(self, name=""):
        sel = self.sel
        # "Cancel" in the custom organism window comes back to this one (the same organism)
        self._after_app(lambda: self.app._add_custom_organism(name=name, back=sel))

    def _add_ncbi(self, ensembl=False):
        q = self.ncbi_entry.get().strip()
        if not q:
            return
        for b in (self.ncbi_btn, self.ens_btn):
            b.configure(state="disabled")
        self.msg.configure(text=tr("Szukam w Ensembl…" if ensembl else "Szukam w NCBI…"),
                           text_color=MUTED)

        def done(prof, err):
            if not self.winfo_exists():
                return
            for b in (self.ncbi_btn, self.ens_btn):
                b.configure(state="normal")
            if prof is None:
                if not (err and "CERTIFICATE_VERIFY_FAILED" in err):
                    self.msg.configure(text=tr(err or "?")[:160], text_color=BAD)
                else:
                    self.msg.configure(text="")
                return
            self.ncbi_entry.delete(0, "end")
            self.msg.configure(text=L("Dodano: ", "Added: ") + prof["name"], text_color=OK)
            self.sel = organisms.species_key(prof)
            self._busy(self._refresh, "both")
            self._fetch_selected()
        (self.app._add_ensembl_organism if ensembl else self.app._add_ncbi_organism)(q, done)

    def _close(self):
        if getattr(self.app, "_org_dlg", None) is self:
            self.app._org_dlg = None
        super()._close()


class PasswordDialog(ctk.CTkToplevel):
    """The sudo password for installing system packages (it is not stored)."""

    def __init__(self, master, packages):
        super().__init__(master)
        self.title("Hasło administratora")
        sc = _wscale(master)
        x, y, w_, h_ = fit_box(master, int(460 * sc), int(230 * sc), over=master)
        self.geometry(f"{int(w_ / sc)}x{int(h_ / sc)}+{x}+{y}")
        self.resizable(False, False)
        self.result = None
        self.configure(fg_color=BG)
        self.after(15, lambda: win_dark_titlebar(self))
        ctk.CTkLabel(self, text="Instalacja pakietów systemowych", font=_font(15, "bold"),
                     text_color=INK).pack(anchor="w", padx=20, pady=(18, 2))
        ctk.CTkLabel(self, text="sudo apt-get install " + " ".join(packages)
                     + "\nPodaj hasło użytkownika (nie jest zapisywane).",
                     font=_font(12), text_color=MUTED, justify="left").pack(anchor="w", padx=20)
        self.e = ctk.CTkEntry(self, show="•", width=420, height=36)
        self.e.pack(padx=20, pady=12)
        self.e.bind("<Return>", lambda _e=None: self._ok())
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", padx=20)
        primary_button(row, "Instaluj", self._ok, width=120).pack(side="right")
        ghost_button(row, "Anuluj", self.destroy, width=100).pack(side="right", padx=8)
        self.after(150, self._focus)

    def _focus(self):
        try:
            self.grab_set()
            self.e.focus_set()
        except tk.TclError:
            pass

    def _ok(self):
        self.result = self.e.get()
        self.destroy()


class DimCover(tk.Toplevel):
    """Dimming the program window for the duration of an operation in the
    progress window: a semi-transparent window over the program window takes the
    clicks and the scrolling (nothing beneath it can be clicked). It follows the
    program window (a move, a minimize)."""

    #: checks of _follow (every 150 ms) with nothing to dim, after which it goes away
    ORPHAN_TICKS = 12

    def __init__(self, master):
        super().__init__(master, bg="#05030B", highlightthickness=0, bd=0, cursor="watch")
        self.withdraw()
        self.overrideredirect(True)
        self._m = master
        self._alive = True
        self._empty = 0
        try:
            self.attributes("-alpha", 0.6)
        except tk.TclError:
            pass
        try:
            self.transient(master)
        except tk.TclError:
            pass
        for ev in ("<Button-1>", "<Button-2>", "<Button-3>", "<MouseWheel>", "<Button-4>",
                   "<Button-5>"):
            self.bind(ev, lambda _e: "break")
        self._follow(first=True)

    def _follow(self, first=False):
        if not self._alive:
            return
        try:
            m = self._m
            if m.state() == "iconic" or not m.winfo_viewable():
                self.withdraw()
                self._empty = 0                  # minimized: nothing can be seen anyway
            else:
                # the last line of defence against a dimming nobody takes back: if there
                # is no window left to dim, it must not go on swallowing clicks
                self._empty = 0 if popups_open() else self._empty + 1
                if self._empty >= self.ORPHAN_TICKS:
                    dim_abandon()
                    return
                g = f"{m.winfo_width()}x{m.winfo_height()}+{m.winfo_rootx()}+{m.winfo_rooty()}"
                if first or self.state() == "withdrawn" or tk.Wm.geometry(self) != g:
                    tk.Wm.geometry(self, g)
                    self.deiconify()
                    self.lift(m)
                    self.on_moved()
        except tk.TclError:
            return
        self.after(150, self._follow)

    def on_moved(self):
        """Overwritten by the progress window (it stays above the dimming)."""

    def close(self):
        self._alive = False
        try:
            self.destroy()
        except tk.TclError:
            pass


class ProgressDialog(ctk.CTkToplevel):
    """The progress window of a data operation. It is modal: it blocks the
    program until the operation ends (the download, building the index and the
    BLAST databases). It can only be cancelled."""

    def __init__(self, master, title, on_cancel):
        # the window first, the dimming after: dim_for binds to this window, and
        # before super().__init__ there is no window to bind to
        super().__init__(master)
        dim_for(self)                          # the program dimmed and unclickable
        self._on_cancel = on_cancel
        self._t0 = time.time()
        self._closing = False
        self._asking = False
        self.title(title)
        self.configure(fg_color=BG)
        self.after(15, lambda: win_dark_titlebar(self))
        self.resizable(False, False)
        w, h = 560, 230
        try:
            master.update_idletasks()
            sc = _wscale(master)
            x, y, w_, h_ = fit_box(master, int(w * sc), int(h * sc), over=master)
            w, h = int(w_ / sc), int(h_ / sc)
            self.geometry(f"{w}x{h}+{x}+{y}")       # CustomTkinter skaluje tylko rozmiar
        except tk.TclError:
            self.geometry(f"{w}x{h}")
        self.transient(master)
        self.protocol("WM_DELETE_WINDOW", self._ask_cancel)
        box = ctk.CTkFrame(self, fg_color=CARD, corner_radius=14, border_width=1,
                           border_color=LINE)
        box.pack(fill="both", expand=True, padx=14, pady=14)
        ctk.CTkLabel(box, text=title, font=_font(16, "bold"), text_color=INK,
                     anchor="w").pack(fill="x", padx=18, pady=(16, 2))
        ctk.CTkLabel(box, text="Program jest zablokowany do zakończenia operacji.",
                     font=_font(12), text_color=MUTED, anchor="w").pack(fill="x", padx=18)
        self.bar = ctk.CTkProgressBar(box, progress_color=BRAND, height=10)
        self.bar.set(0)
        self.bar.pack(fill="x", padx=18, pady=(14, 6))
        self.msg = ctk.CTkLabel(box, text="Uruchamiam…", font=_font(12), text_color=INK,
                                anchor="w", justify="left", wraplength=300)
        self.msg.pack(fill="x", padx=18)
        fitwrap(self.msg)
        row = ctk.CTkFrame(box, fg_color="transparent")
        row.pack(fill="x", padx=18, pady=(8, 14), side="bottom")
        self.clock = ctk.CTkLabel(row, text="0:00", font=_font(12, mono=True),
                                  text_color=MUTED)
        self.clock.pack(side="left")
        self.stop = ghost_button(row, "Przerwij", self._ask_cancel, width=110)
        self.stop.pack(side="right")
        self.after(80, self._grab)
        self._tick()

    def _grab(self):
        try:
            self.lift()
            self.grab_set()
            self.focus_set()
        except tk.TclError:
            self.after(120, self._grab)

    def _raise(self):
        if self._closing:
            return
        try:
            self.lift()
        except tk.TclError:
            pass

    def _tick(self):
        if self._closing:
            return
        try:                    # the progress window always holds the program's lock
            if self.grab_current() is None and not self._asking:
                self._grab()
        except (tk.TclError, KeyError):
            pass
        t = int(time.time() - self._t0)
        self.clock.configure(text=f"{t // 3600}:{t % 3600 // 60:02d}:{t % 60:02d}"
                             if t >= 3600 else f"{t // 60}:{t % 60:02d}")
        self.after(1000, self._tick)

    def update_progress(self, msg, frac):
        if msg:
            self.msg.configure(text=msg)
        if frac is None:
            if self.bar.cget("mode") != "indeterminate":
                self.bar.configure(mode="indeterminate")
                self.bar.start()
        else:
            if self.bar.cget("mode") != "determinate":
                self.bar.stop()
                self.bar.configure(mode="determinate")
            self.bar.set(frac)

    def _ask_cancel(self):
        if self.stop.cget("state") == "disabled":
            return
        self._asking = True
        try:
            ok = messagebox.askyesno(APP_NAME, "Przerwać operację? Pobieranie zostanie "
                                               "wznowione przy następnej próbie.", parent=self)
        finally:
            self._asking = False
            self.after(50, self._grab)
        if ok:
            self.stop.configure(state="disabled", text="Przerywam…")
            self.msg.configure(text="Przerywam…")
            self._on_cancel()

    def close(self):
        self._closing = True
        try:
            self.bar.stop()
            self.grab_release()
        except tk.TclError:
            pass
        self.destroy()                       # <Destroy> gives the dimming back


class ProjectDeleteDialog(DialogBase):
    """Deleting a project that standalone tool analyses are linked to.

    The link is a reference only: the analyses live outside the project and have
    names of their own, so deleting the project does not take them. The program
    says that outright and offers — as a choice, not by default — to delete them
    as well.

    result = True (delete the project) | None (do nothing); also = whether to
    delete the sets too.
    """

    def __init__(self, parent, name, n_genes, root, linked):
        super().__init__(parent)
        self.withdraw()
        self.result, self.also = None, False
        self.title(tr("Usuń projekt"))
        self.configure(fg_color=BG)
        self.resizable(False, False)
        box = ctk.CTkFrame(self, fg_color=CARD, corner_radius=16, border_width=1,
                           border_color=LINE)
        box.pack(fill="both", expand=True, padx=12, pady=12)
        # a spacer: without it the window narrows to the shortest label and the text
        # about
        # what will disappear from disk breaks into five lines
        ctk.CTkFrame(box, fg_color="transparent", height=1, width=510,
                     corner_radius=0).pack()
        ctk.CTkLabel(box, text=L(f"Usunąć projekt „{name}”?", f"Delete project “{name}”?"),
                     font=_font(16, "bold"), text_color=INK, anchor="w").pack(
            fill="x", padx=20, pady=(18, 4))
        ile = (f"{n_genes} " + report.plural(n_genes, "gen", "geny", "genów")) \
            if i18n.LANG != "en" else (f"{n_genes} "
                                       + ("gene" if n_genes == 1 else "genes"))
        fitwrap(ctk.CTkLabel(
            box, text=L(f"{ile}, wszystkie wyniki i raporty projektu zostaną trwale usunięte "
                        f"z dysku:\n{root}\nTej operacji nie można cofnąć.",
                        f"{ile}, all of the project\u2019s results and reports will be "
                        f"permanently deleted from disk:\n{root}\nThis cannot be undone."),
            font=_font(12), text_color=MUTED, anchor="w", justify="left",
            wraplength=470)).pack(fill="x", padx=20)
        names = ", ".join(f"{it['name']} ({tr(dict(parent.NAV_ITEMS).get(it['tool'], it['tool']))})"
                          for it in linked[:6])
        if len(linked) > 6:
            names += f" +{len(linked) - 6}"
        fitwrap(ctk.CTkLabel(
            box, text=L(f"Z tym projektem powiązane są analizy narzędzi: {names}. "
                        "Leżą poza projektem i zostaną na dysku jako samodzielne zestawy.",
                        f"Analyses of the tools are linked to this project: {names}. "
                        "They live outside the project and will remain on disk as "
                        "standalone sets."),
            font=_font(11), text_color=WARN, anchor="w", justify="left",
            wraplength=470)).pack(fill="x", padx=20, pady=(12, 2))
        self.also_box = ctk.CTkCheckBox(
            box, text=L(f"Usuń też powiązane zestawy ({len(linked)})",
                        f"Delete the linked sets too ({len(linked)})"),
            font=_font(12), checkbox_width=20, checkbox_height=20)
        self.also_box.pack(anchor="w", padx=20, pady=(8, 2))
        row = ctk.CTkFrame(box, fg_color="transparent")
        row.pack(fill="x", padx=20, pady=(14, 18))
        ctk.CTkButton(row, text=tr("Usuń projekt"), command=self._go, width=150, height=34,
                      corner_radius=10, fg_color="transparent", hover_color=ALERT,
                      border_width=1, border_color=ALERT_LINE, text_color="#FF9DBC",
                      font=_font(12, "bold")).pack(side="right")
        ghost_button(row, "Anuluj", self._close, width=110).pack(side="right", padx=(0, 8))
        self.bind("<Escape>", lambda _e=None: self._close())
        self.protocol("WM_DELETE_WINDOW", self._close)
        self._show(parent)

    def _go(self):
        self.result, self.also = True, bool(self.also_box.get())
        self._close()


class UpdateDialog(DialogBase):
    """There is a newer version of the program — what changes and whether to
    update.

    Nothing happens by itself: the window shows the version numbers and the
    changelog entry, and the update starts only after a click. A change in the
    first number of the version is a change in the methodology — the window then
    says outright that results may differ, because that is the one thing in a
    scientific program that really hurts.

    result = "update" | "later" (not now) | "skip" (skip this version)
    """

    W, H = 640, 560

    def __init__(self, parent, info):
        super().__init__(parent)
        self.withdraw()
        self.result = "later"
        self.info = info
        self.title(tr("Aktualizacja programu"))
        self.configure(fg_color=BG)
        fit_minsize(self, 560, 420, over=parent)
        box = ctk.CTkFrame(self, fg_color=CARD, corner_radius=16, border_width=1,
                           border_color=LINE)
        box.pack(fill="both", expand=True, padx=12, pady=12)
        ver = str(info.get("version", ""))
        ctk.CTkLabel(box, text=L("Jest nowsza wersja programu", "A newer version is available"),
                     font=_font(18, "bold"), text_color=INK, anchor="w").pack(
            fill="x", padx=22, pady=(18, 2))
        fitwrap(ctk.CTkLabel(box, text=L(f"Masz {APP_VERSION}, dostępna jest {ver}.",
                                         f"You have {APP_VERSION}, version {ver} is available."),
                             font=_font(13), text_color=MUTED, anchor="w",
                             justify="left")).pack(fill="x", padx=22, pady=(0, 10))
        self.blocked = [str(x) for x in (info.get("blocked") or [])]
        if self.blocked:
            stop = ctk.CTkFrame(box, fg_color=CARD2, corner_radius=10, border_width=1,
                                border_color=BAD)
            stop.pack(fill="x", padx=22, pady=(0, 10))
            fitwrap(ctk.CTkLabel(stop, text=L(
                "Aktualizacja wstrzymana — w folderze programu są zmiany, których nie "
                "wolno nadpisać:", "The update is on hold — the program folder contains "
                "changes that must not be overwritten:"),
                font=_font(12, "bold"), text_color=BAD, anchor="w", justify="left",
                wraplength=520)).pack(fill="x", padx=14, pady=(10, 2))
            for b in self.blocked:
                bullet_row(stop, tr(b), MUTED, 12, 500).pack(fill="x", padx=14, pady=1)
            fitwrap(ctk.CTkLabel(stop, text=L(
                "Scalenie nowej wersji z własnymi zmianami należy do Ciebie — program "
                "nie ruszy Twojego kodu.",
                "Merging the new version with your own changes is up to you — the "
                "program will not touch your code."),
                font=_font(12), text_color=MUTED, anchor="w", justify="left",
                wraplength=520)).pack(fill="x", padx=14, pady=(4, 10))
        if info.get("methodology"):
            warn = ctk.CTkFrame(box, fg_color=CARD2, corner_radius=10, border_width=1,
                                border_color=WARN)
            warn.pack(fill="x", padx=22, pady=(0, 10))
            fitwrap(ctk.CTkLabel(warn, text=L(
                "Zmienia się pierwsza liczba wersji, czyli metodyka: wyniki policzone "
                "nowszą wersją mogą się różnić od dotychczasowych. Numer wersji jest "
                "zapisany w każdym wyniku, więc starsze pozostają czytelne.",
                "The first number of the version changes, which means the methodology "
                "changes: results computed with the newer version may differ from the "
                "previous ones. Every result stores the version it was computed with, so "
                "older ones remain readable."),
                font=_font(12), text_color=WARN, anchor="w", justify="left",
                wraplength=520)).pack(fill="x", padx=14, pady=10)
        ctk.CTkLabel(box, text=L("Co się zmienia", "What changes"), font=_font(13, "bold"),
                     text_color=INK, anchor="w").pack(fill="x", padx=22, pady=(4, 4))
        txt = ctk.CTkTextbox(box, font=_font(12), fg_color=CARD2, text_color=INK,
                             wrap="word", corner_radius=10, height=230)
        txt.pack(fill="both", expand=True, padx=22)
        tb = txt._textbox
        tb.tag_configure("h1", font=_font(15, "bold"))
        tb.tag_configure("h2", font=_font(13, "bold"), foreground=BRAND_LIGHT, spacing1=8)
        tb.tag_configure("b", font=_font(12, "bold"))
        md_list_tags(txt, _wscale(self))
        notes = str(info.get("notes") or "").strip()
        md_insert(txt, notes or L("Historia zmian tej wersji nie jest dostępna.",
                                  "The change log for this version is not available."))
        txt.configure(state="disabled")
        row = ctk.CTkFrame(box, fg_color="transparent")
        row.pack(fill="x", padx=22, pady=(14, 18))
        # wersja zainstalowana z pakietu nie ma repozytorium: tam aktualizacja to
        # pobranie nowego instalatora, a nie `git pull`
        if self.blocked:
            label, what = L("Otwórz folder programu", "Open the program folder"), "folder"
        elif info.get("can_pull", True):
            label, what = L("Zaktualizuj teraz", "Update now"), "update"
        else:
            # a copy installed from a package: a new one is downloaded from the releases page
            label, what = L("Pobierz nową wersję", "Download the new version"), "update"
        primary_button(row, label, lambda w=what: self._done(w), width=190).pack(side="right")
        ghost_button(row, L("Nie teraz", "Not now"), lambda: self._done("later"),
                     width=120).pack(side="right", padx=(8, 8))
        ghost_button(row, L("Pomiń tę wersję", "Skip this version"),
                     lambda: self._done("skip"), width=150).pack(side="left")
        self.bind("<Escape>", lambda _e=None: self._done("later"))
        self.protocol("WM_DELETE_WINDOW", lambda: self._done("later"))
        sc = _wscale(parent)
        self._show(parent, size=(int(self.W * sc), int(self.H * sc)))

    def _done(self, what):
        self.result = what
        self._close()


class ProjectDataDialog(DialogBase):
    """The project was computed on data other than what is in the program now.

    The reference data is kept per release (data/organisms/<Species>/<release>),
    so downloading a newer RefSeq does not delete the old one — an old project
    can usually be computed on exactly what it stood on. If those files are
    gone, however, the program says so outright instead of quietly computing
    something else.

    result = "project" (the project's data) | "current" | "data" (open Data and
    databases) | None (change nothing).
    """

    def __init__(self, parent, name, saved, now, state, diffs):
        super().__init__(parent)
        self.withdraw()
        self.result = None
        self.title(tr("Dane projektu"))
        self.configure(fg_color=BG)
        self.resizable(False, False)
        box = ctk.CTkFrame(self, fg_color=CARD, corner_radius=16, border_width=1,
                           border_color=LINE)
        box.pack(fill="both", expand=True, padx=12, pady=12)
        ctk.CTkLabel(box, text=L("Dane tego projektu", "This project\u2019s data"),
                     font=_font(16, "bold"), text_color=INK, anchor="w").pack(
            fill="x", padx=20, pady=(18, 2))
        gone = state == "missing"
        head = (L(f"Projekt „{name}” policzono na danych, których nie ma już na dysku.",
                  f"Project \u201c{name}\u201d was computed on data that is no longer "
                  "on disk.")
                if gone else
                L(f"Projekt „{name}” policzono na innych danych niż te, "
                  "które są teraz ustawione.",
                  f"Project \u201c{name}\u201d was computed on data other than the one "
                  "set in the program now."))
        fitwrap(ctk.CTkLabel(box, text=head, font=_font(12), text_color=MUTED, anchor="w",
                             justify="left", wraplength=470)).pack(fill="x", padx=20)
        grid = ctk.CTkFrame(box, fg_color="transparent")
        grid.pack(fill="x", padx=20, pady=(12, 4))
        grid.grid_columnconfigure(1, weight=1, minsize=340)
        rows = [(L("Dane projektu", "The project\u2019s data"),
                 saved.get("data_version") or saved.get("organism") or "\u2014"),
                (L("Dane w programie", "Data in the program"),
                 now.get("data_version") or now.get("organism") or "\u2014")]
        for r, (k, v) in enumerate(rows):
            ctk.CTkLabel(grid, text=k, font=_font(11, "bold"), text_color=MUTED,
                         anchor="w", width=150).grid(row=r, column=0, sticky="w", pady=4)
            ctk.CTkLabel(grid, text=v, font=_font(12), text_color=INK, anchor="w",
                         justify="left", wraplength=340).grid(row=r, column=1,
                                                              sticky="w", pady=4)
        extra = [d for d in diffs if not d.startswith("wersja danych")]
        if extra:
            fitwrap(ctk.CTkLabel(box, text="\u2022 " + ("\n\u2022 ".join(tr(d) for d in extra)),
                                 font=_font(11), text_color=WARN, anchor="w",
                                 justify="left", wraplength=470)).pack(
                fill="x", padx=20, pady=(2, 0))
        note = (L("Możesz policzyć projekt na obecnych danych — program odnotuje zmianę "
                  "w projekcie i w raporcie. Żeby wrócić do poprzedniego wydania, pobierz "
                  "je ponownie na stronie „Dane i bazy”.",
                  "You can compute the project on the current data \u2014 the program records "
                  "the change in the project and in the report. To go back to the previous "
                  "release, download it again on the \u201cData and databases\u201d page.")
                if gone else
                L("Wyniki policzone na różnych wydaniach danych nie są wprost porównywalne. "
                  "Program odnotuje w projekcie i w raporcie, na czym liczył.",
                  "Results computed on different data releases are not directly comparable. "
                  "The program records in the project and in the report what it used."))
        fitwrap(ctk.CTkLabel(box, text=note, font=_font(11), text_color=MUTED, anchor="w",
                             justify="left", wraplength=470)).pack(
            fill="x", padx=20, pady=(10, 0))
        row = ctk.CTkFrame(box, fg_color="transparent")
        row.pack(fill="x", padx=20, pady=(14, 18))
        if gone:
            primary_button(row, "Licz na obecnych", lambda: self._pick("current"),
                           width=170).pack(side="right")
            ghost_button(row, "Otwórz „Dane i bazy”", lambda: self._pick("data"),
                         width=180).pack(side="right", padx=(0, 8))
        else:
            primary_button(row, "Licz na danych projektu", lambda: self._pick("project"),
                           width=200).pack(side="right")
            ghost_button(row, "Licz na obecnych", lambda: self._pick("current"),
                         width=160).pack(side="right", padx=(0, 8))
        self.bind("<Escape>", lambda _e=None: self._close())
        self.protocol("WM_DELETE_WINDOW", self._close)
        self._show(parent)

    def _pick(self, what):
        self.result = what
        self._close()


class RunOpenDialog(DialogBase):
    """The previous results of a standalone tool.

    Such a tool does not belong to a project — it computes from whatever is
    pasted into it — so its analyses live in named sets of their own
    (results/<tool>/<name>/). This window shows them all: one analysis can be
    loaded into the form, a set can be chosen for the next ones to go into, or
    one that serves no purpose any more can be deleted.

    result = ("load", path, set name) | ("pick", set name) | None
    """

    def __init__(self, parent, base, tool, heading):
        super().__init__(parent)
        self.withdraw()
        self.result = None
        self._base, self._tool = base, tool
        self.title(tr("Poprzednie wyniki"))
        self.configure(fg_color=BG)
        self.resizable(False, False)
        box = ctk.CTkFrame(self, fg_color=CARD, corner_radius=16, border_width=1,
                           border_color=LINE)
        box.pack(fill="both", expand=True, padx=12, pady=12)
        ctk.CTkLabel(box, text=L("Poprzednie wyniki — ", "Previous results — ") + tr(heading),
                     font=_font(16, "bold"), text_color=INK, anchor="w").pack(
            fill="x", padx=20, pady=(18, 2))
        fitwrap(ctk.CTkLabel(
            box, text=L("Każdy zestaw to osobny folder z analizami tego narzędzia. "
                        "„Wczytaj” wstawia zapisaną analizę do formularza, „Dopisuj tutaj” "
                        "kieruje kolejne analizy do tego zestawu.",
                        "Each set is a separate folder with this tool’s analyses. "
                        "“Load” puts a saved analysis back into the form, "
                        "“Append here” sends further analyses to that set."),
            font=_font(11), text_color=MUTED, anchor="w", justify="left",
            wraplength=520)).pack(fill="x", padx=20, pady=(0, 8))
        self._list = ctk.CTkScrollableFrame(box, fg_color="transparent", width=540,
                                            height=300)
        self._list.pack(fill="both", expand=True, padx=12, pady=(0, 4))
        row = ctk.CTkFrame(box, fg_color="transparent")
        row.pack(fill="x", padx=20, pady=(8, 18))
        ghost_button(row, "Zamknij", self._close, width=110).pack(side="right")
        self._fill()
        self.bind("<Escape>", lambda _e=None: self._close())
        self.protocol("WM_DELETE_WINDOW", self._close)
        self._show(parent)

    def _fill(self):
        from gyracore_primer.assays import results as R
        for w in self._list.winfo_children():
            w.destroy()
        items = runs.list_runs(self._base, self._tool)
        if not items:
            fitwrap(ctk.CTkLabel(
                self._list, text=L("Nie ma jeszcze żadnego zestawu. Policz coś — analiza "
                                   "zapisze się sama, a zestaw bez nazwy dostanie datę.",
                                   "There is no set yet. Compute something — the analysis "
                                   "saves itself, and a set with no name is named by date."),
                font=_font(12), text_color=MUTED, anchor="w", justify="left",
                wraplength=500)).pack(fill="x", padx=8, pady=10)
            return
        for it in items:
            card = ctk.CTkFrame(self._list, fg_color=CARD2, corner_radius=12,
                                border_width=1, border_color=LINE)
            card.pack(fill="x", padx=4, pady=(0, 8))
            head = ctk.CTkFrame(card, fg_color="transparent")
            head.pack(fill="x", padx=12, pady=(10, 2))
            ctk.CTkLabel(head, text=it["name"], font=_font(13, "bold"), text_color=INK,
                         anchor="w").pack(side="left")
            n = it["n"]
            ile = (f"{n} " + report.plural(n, "analiza", "analizy", "analiz")) \
                if i18n.LANG != "en" else (f"{n} " + ("analysis" if n == 1 else "analyses"))
            ctk.CTkLabel(head, text=f"  {ile} · {it['updated']}", font=_font(11),
                         text_color=MUTED, anchor="w").pack(side="left")
            ghost_button(head, "Usuń", lambda n=it["name"], d=it["dir"]: self._delete(n, d),
                         width=72).pack(side="right")
            ghost_button(head, "Dopisuj tutaj", lambda n=it["name"]: self._pick(n),
                         width=130).pack(side="right", padx=(0, 6))
            for a in R.listing(it["dir"]):
                r = ctk.CTkFrame(card, fg_color="transparent")
                r.pack(fill="x", padx=12, pady=(2, 2))
                desc = a["label"] or a["file"]
                ctk.CTkLabel(r, text=f"· {desc}", font=_font(11), text_color=INK,
                             anchor="w").pack(side="left")
                ctk.CTkLabel(r, text=f"  {a['saved']}", font=_font(11), text_color=MUTED,
                             anchor="w").pack(side="left")
                ghost_button(r, "Wczytaj",
                             lambda p=a["path"], n=it["name"]: self._load(p, n),
                             width=90).pack(side="right")
                # the previous versions of the same calculation: the same result adds
                # nothing, a different one leaves a trace that can be returned to
                for v in R.version_list(a["path"]):
                    vr = ctk.CTkFrame(card, fg_color="transparent")
                    vr.pack(fill="x", padx=(34, 12), pady=(0, 2))
                    ctk.CTkLabel(vr, text=L("⤷ poprzednia wersja", "⤷ previous version"),
                                 font=_font(10), text_color=MUTED, anchor="w").pack(side="left")
                    ctk.CTkLabel(vr, text=f"  {v['when']} · {v['program']}", font=_font(10),
                                 text_color=MUTED, anchor="w").pack(side="left")
                    ghost_button(vr, "Usuń", lambda p=v["path"]: self._drop_version(p),
                                 width=64, height=26).pack(side="right")
                    ghost_button(vr, "Wczytaj",
                                 lambda p=v["path"], n=it["name"]: self._load(p, n),
                                 width=80, height=26).pack(side="right", padx=(0, 6))
            ctk.CTkFrame(card, fg_color="transparent", height=6).pack()

    def _delete(self, name, path):
        if not messagebox.askyesno(APP_NAME, tr("Usunąć zestaw") + f" „{name}”? "
                                   + tr("Zapisane w nim analizy przepadną.")):
            return
        left = runs.delete_run(path)
        if left:
            messagebox.showwarning(APP_NAME, tr("Nie udało się usunąć wszystkiego: ")
                                   + os.path.basename(left[0]))
        self._covered(self._fill)

    def _drop_version(self, path):
        """Deletes one stored version — the record it belongs to stays."""
        from gyracore_primer.assays import results as R
        if not messagebox.askyesno(APP_NAME, tr("Usunąć tę wersję wyniku?")):
            return
        if not R.delete_version(path):
            messagebox.showwarning(APP_NAME, tr("Nie udało się usunąć tej wersji."))
        self._covered(self._fill)

    def _pick(self, name):
        self.result = ("pick", name)
        self._close()

    def _load(self, path, name):
        self.result = ("load", path, name)
        self._close()


# ══════════════════════════════════════════════════════════════════════════════
#  APLIKACJA
# ══════════════════════════════════════════════════════════════════════════════
class GyraCorePrimerApp(ctk.CTk):
    def __init__(self):
        self.cfg = load_settings()
        # the first run: the system language; afterwards whatever the user chose
        i18n.set_lang(self.cfg.get("lang") or i18n.system_lang())
        ctk.set_appearance_mode("dark")              # program ma tylko ciemny motyw
        super().__init__(fg_color=BG)
        self.title(f"{APP_NAME} {APP_VERSION}")
        self._max_main()
        self._set_icon()
        self.q: "queue.Queue" = queue.Queue()
        try:                      # BLAST+ from the settings / the program folder → PATH
            from gyracore_primer.system import blast
            blast.ensure_path(self.cfg)
        except Exception:                                    # noqa: BLE001
            pass
        # the terms of use: before anything is shown and before the program computes
        # anything
        try:
            ask_consent(self, self.cfg)
        except ConsentDeclined:
            self.destroy()          # without this a live main window would be left with no event loop
            raise
        self.info = env.platform_info(self.cfg)
        self.bridge = bridge.make(self.info)
        self.checks = []
        #: optional packages ticked to go in with "install everything missing"
        self._env_bulk = {}
        #: the documentation written in this run - a second click only opens it
        self._handbook = ""
        self.cancel_event = threading.Event()
        self.busy = None                       # a description of the operation under way
        self.results = []                      # the list of gene dicts
        self.results_dir = ""
        self.project_path = ""                 # the current project (empty = none)
        self.project_name = ""
        self._project_hint = ""                # the page to enter after opening a project
        self.sel_gene = None
        # the splash screen; the program window stays hidden until everything is loaded
        self.withdraw()
        self._t_start = time.time()
        self._splash = None
        try:
            self._splash = Splash(self, ctk.ScalingTracker.get_window_scaling(self))
            self._splash_step(0.04, "Uruchamiam…")
        except Exception:                                    # noqa: BLE001
            self._splash = None
        # The static pages (the terms, "About the program") are built under the page
        # that is showing, once the window is up: "About the program" alone costs
        # about a second of the start, and nobody starts the program to read it.
        self._build(lazy=True)
        self.after(500, self._sb_poll)        # the menu: checking the cursor position
        self.show(self._start_page())
        self._ui_ready = True
        self._splash_step(0.55, "Sprawdzam środowisko…")
        self.after(80, self._poll)
        self.after(120, self._prerender)
        self.after(600, self._build_pending_bg)   # the static pages, under the window
        self.after(300, lambda: self.refresh_checks(first=True))
        self.after(4000, self._update_at_start)       # after the window has loaded, in the background
        # finish deleting the projects whose files were locked at deletion time
        try:
            _base = self._projects_base()          # reading a window field — in the main thread
        except (AttributeError, tk.TclError):
            _base = self.cfg.get("outdir") or DEFAULT_OUT
        threading.Thread(target=lambda b=_base: projects.cleanup_deleted(b),
                         daemon=True).start()
        # Windows: the current set of trusted Windows certificates for the window
        if IS_WIN and net is not None:
            threading.Thread(target=self._export_ca, daemon=True).start()
        self.after(400, self._splash_wait)
        self.protocol("WM_DELETE_WINDOW", self._close)

    # ── okno ─────────────────────────────────────────────────────────────────
    def _max_main(self):
        """The program starts filling the whole work area of the screen (without the
        taskbar).

        The window shows the menu, the tool card and the result preview at once,
        so a small window out of nowhere will not do here. The size is set right
        away, and the "maximized" state is given to the window while it is still
        invisible (_maximize_now), so that nothing jumps once it is shown.
        Making the window smaller is left to the user — the "restore" button
        works normally.
        """
        try:
            self.update_idletasks()
            sc = ctk.ScalingTracker.get_window_scaling(self) or 1.0
        except Exception:                                    # noqa: BLE001
            sc = 1.0
        l, t, r, b = work_area(self)
        w, h = max(640, int((r - l) / sc)), max(480, int((b - t) / sc))
        self.geometry(f"{w}x{h}+{l}+{t}")
        self._home_xy = (l, t)
        self._want_max = True
        self.minsize(min(1180, w), min(740, h))

    def _maximize_now(self):
        """The "maximized" state — given once, to a window that is still invisible.

        Merely stretching the geometry looks the same, but the system would
        treat the window as an ordinary one: the "restore" button would have
        nothing to go back to, and snapping to the edges would behave
        differently.
        """
        if not getattr(self, "_want_max", False):
            return
        self._want_max = False
        try:
            if IS_WIN:
                self.state("zoomed")
            else:
                self.attributes("-zoomed", True)     # X11; gdzie indziej zostaje geometria
        except tk.TclError:
            pass

    def _set_icon(self):
        try:
            ico = os.path.join(ASSETS, "primer_design_icon.ico")
            if sys.platform.startswith("win") and os.path.isfile(ico):
                self.iconbitmap(ico)
                self.iconbitmap(default=ico)       # dialogs as well
            img = tk.PhotoImage(file=os.path.join(ASSETS, "primer_design_icon_64.png"))
            self.iconphoto(True, img)
            self._icon_ref = img
        except tk.TclError:
            pass

    def _img(self, name, size):
        # the folder is named in the call itself: the program opens only its own
        # pictures, and tests/test_images.py reads that from here
        im = Image.open(os.path.join(ASSETS, name))
        return ctk.CTkImage(light_image=im, dark_image=im, size=(size, size))

    LAZY_PAGES = ("privacy", "about")          # statyczne strony: przy przebudowie w tle

    def _page_builders(self):
        return (("project", self._page_project), ("pdata", self._page_pdata),
                ("design", self._page_design), ("results", self._page_results),
                ("oligo", self._page_oligo), ("cloning", self._page_cloning),
                ("snp", self._page_snp), ("methyl", self._page_methyl),
                ("dpcr", self._page_dpcr), ("data", self._page_data), ("env", self._page_env),
                ("privacy", self._page_privacy), ("about", self._page_about))

    PAGE_OFF = -20000                         # invisible pages: beyond the container's edge

    def _make_page(self, key, builder):
        """A page in the page container: the chosen one fills the container, the rest
        stand beyond its edge (invisible). This does not depend on the stacking
        order of the windows, which on Windows was sometimes unreliable."""
        fr = ctk.CTkFrame(self.page_host, fg_color="transparent")
        builder(fr)
        self.pages[key] = fr
        self._place_page(key, fr, key == getattr(self, "current", None))
        return fr

    def _place_page(self, key, fr, shown):
        """Lays out one page.

        The visible page grows with the container (relwidth/relheight), while the
        hidden ones get a **fixed** size. That is the difference between a smooth
        and a jerky window resize: while dragging, the widgets of one page are
        recomputed, not of all eleven at once (there are over 2800 of them in the
        window). A hidden page adapts to the new size only when it is switched to
        — that is, under the "Loading..." cover, which exists for exactly that.
        """
        try:
            if shown:
                tk.Place.place_configure(fr, x=0, y=0, relwidth=1, relheight=1,
                                         width="", height="")
            else:
                host = self.page_host
                w = max(100, host.winfo_width())
                h = max(100, host.winfo_height())
                tk.Place.place_configure(fr, x=self.PAGE_OFF, y=0, relwidth="",
                                         relheight="", width=w, height=h)
        except tk.TclError:
            pass

    def _place_pages(self):
        """The chosen page inside the container, the rest outside it."""
        cur = getattr(self, "current", None)
        # a copy of the list, not the dict itself: pages are built in the background, so
        # self.pages may grow while it is being iterated over
        for k, fr in list(getattr(self, "pages", {}).items()):
            self._place_page(k, fr, k == cur)

    def _keep_current_on_top(self):
        self._place_pages()

    def _ensure_page(self, key):
        """A page built in the background — when it is needed sooner, we build it at
        once."""
        pend = getattr(self, "_pending_pages", {})
        if key in pend:
            self._make_page(key, pend.pop(key))

    def _build_pending_bg(self):
        """The remaining pages are built one by one, under the current page
        (invisibly)."""
        pend = getattr(self, "_pending_pages", {})
        if not pend:
            return
        if getattr(self, "_rebuilding", False) or getattr(self, "_cover", None) is not None:
            self.after(200, self._build_pending_bg)
            return
        key = next(iter(pend))
        self._make_page(key, pend.pop(key))
        if pend:
            self.after(80, self._build_pending_bg)

    def _build(self, lazy=False):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self._build_sidebar()
        self.main = ctk.CTkFrame(self, fg_color=BG, corner_radius=0)
        self.main.grid(row=0, column=1, sticky="nsew")
        self.main.grid_rowconfigure(1, weight=1)
        self.main.grid_columnconfigure(0, weight=1)
        self._build_footer()
        self.banner = ctk.CTkFrame(self.main, fg_color="transparent", height=0)
        self.banner.grid(row=0, column=0, sticky="ew", padx=24, pady=(16, 0))
        # the page container: a plain Tk frame (without CustomTkinter's background canvas)
        self.page_host = tk.Frame(self.main, bg=BG[1], highlightthickness=0, bd=0)
        self.page_host.grid(row=1, column=0, sticky="nsew", padx=24, pady=16)
        self.pages = {}
        self._pending_pages = {}
        for key, builder in self._page_builders():
            if lazy and key in self.LAZY_PAGES:
                self._pending_pages[key] = builder
                continue
            self._splash_step(0.08 + 0.07 * len(self.pages), "Przygotowuję okno…")
            self._make_page(key, builder)
        self._update_banner()

    #: the order follows the workflow: the project (with what belongs to it) → the tools
    #: samodzielne → ustawienia
    NAV_ITEMS = (("project", "Projekt"),
                 ("pdata", "Dane projektu"),
                 ("design", "Startery"),
                 ("results", "Wyniki i podgląd"),
                 ("oligo", "Analizator oligo"), ("cloning", "Klonowanie"),
                 ("snp", "Genotypowanie SNP"), ("methyl", "Metylacja"), ("dpcr", "dPCR"),
                 ("data", "Dane i bazy"), ("env", "Środowisko"), ("about", "O programie"))
    #: subordinate entries: what belongs to a project stands in the menu under "Project"
    #: and becomes available only once a project is open
    NAV_CHILDREN = {"project": ("pdata", "design", "results")}
    #: the pages that belong to a project: primer design (the project owns the primers,
    #: because it gathers the genes, the data and the report) and its preview. The other
#: tools
    #: are standalone — they compute from whatever is pasted into them and save
#: themselves in their own,
    #: nazwanych zestawach (zobacz gyracore_primer/data/runs.py)
    PROJECT_PAGES = ("pdata", "design", "results")
    #: the pages where things are computed — here we check whether a tool has what it needs
    TOOL_PAGES = ("design", "oligo", "cloning", "snp", "methyl", "dpcr")
    #: the expanded menu: the starting width and the room its entries may claim.
    #: "Genotypowanie SNP" did not fit in a fixed 250 px and was cut in half, so
    #: the width is measured from the entries themselves (_sb_width_for_labels)
    SB_WIDE, SB_NARROW = 250, 88
    SB_WIDE_MAX = 340
    #: the width of a button in a row of the "Environment" page — one for all of them,
    #: so that "Download BLAST+", "Choose a folder...", "Install" and "Set" are equal
    ENV_BTN_W = 150

    def _nav_img(self, name, size=20, dim=False):
        """A menu icon; `dim` — the dimmed version for entries blocked without a
        project (a dimmed label alone next to a bright icon looked like a
        fault)."""
        im = Image.open(os.path.join(ASSETS, "nav", f"{name}.png")).convert("RGBA")
        if dim:
            r, g, b, a = im.split()
            im = Image.merge("RGBA", (r, g, b, a.point(lambda v: int(v * 0.45))))
        return ctk.CTkImage(im, im, (size, size))

    SB_OFF = -32000                                 # ukryte menu: poza ekranem

    def _build_sidebar(self):
        """A menu that slides out as on web pages.

        * The narrow icon bar (88 px) is a permanent part of the program window
          — the content beside it is never recomputed.
        * The expanded menu is a SEPARATE, ready borderless window, drawn at
          startup and kept off screen. The system keeps the window's image, so
          sliding the menu out is only a move of a ready image — with no drawing
          and no jumps.
        * Both sets (the bar and the menu) are permanent: each has its own
          language switch (a globe / an EN PL pill), so nothing is swapped."""
        self._sb_collapsed = True
        self._problems = {"env": False, "data": False}
        #: subordinate entries (under "Project") — a smaller label and tile
        self._nav_under = {c for cs in self.NAV_CHILDREN.values() for c in cs}
        self._sb_sets = []
        self._img_collapse = self._nav_img("collapse", 16)
        self._img_expand = self._nav_img("expand", 16)
        self._globe = self._nav_img("globe", 16)
        self._icon46 = self._img("primer_design_icon_128.png", 46)
        self._nav_icons = {k: self._nav_img(k, 20) for k, _l in self.NAV_ITEMS}
        self._nav_icons_dim = {k: self._nav_img(k, 20, dim=True)
                               for k in self.PROJECT_PAGES}
        # 1) the narrow bar in the window (full-width content, clipped to 88 px)
        rail = tk.Frame(self, bg=NAVY, highlightthickness=0, bd=0,
                        width=self._px(self.SB_NARROW))
        rail.grid(row=0, column=0, sticky="ns")
        rail.grid_propagate(False)
        rail.pack_propagate(False)
        self.sb = self.sb_space = rail
        self.SB_WIDE = self._sb_width_for_labels()
        inner = ctk.CTkFrame(rail, fg_color=NAVY, corner_radius=0, width=self.SB_WIDE)
        inner.pack_propagate(False)
        inner.place(x=0, y=0, relheight=1)
        R = self._sb_content(inner, wide=False)
        self.nav, self.nav_lbl = R["nav"], R["lbl"]
        self.lang_btn = R["lang"]
        edge = tk.Frame(rail, bg=LANG_LINE, highlightthickness=0, bd=0)
        tk.Place.place_configure(edge, relx=1.0, x=-1, y=0, relheight=1, width=1)
        self.after_idle(lambda: tk.Misc.lift(edge) if edge.winfo_exists() else None)
        # 2) the expanded menu: a separate window, ready, off screen
        old = getattr(self, "sb_win", None)
        if old is not None:
            try:
                ctk.ScalingTracker.remove_window(None, old)
                ctk.ScalingTracker.window_dpi_scaling_dict.pop(old, None)
                old.destroy()
            except tk.TclError:
                pass
        # A plain Tk window (not CTkToplevel): on Windows CTkToplevel hides the window
        # while creating it and calls update(), which froze the window rebuild.
        win = tk.Toplevel(self, bg=NAVY, highlightthickness=0, bd=0)
        win.withdraw()
        win.overrideredirect(True)
        ctk.ScalingTracker.add_window(lambda *_a: None, win)
        ctk.ScalingTracker.window_dpi_scaling_dict[win] = \
            ctk.ScalingTracker.window_dpi_scaling_dict.get(self, 1.0)
        if not IS_WIN:
            try:
                win.transient(self)        # X11: zawsze nad oknem programu
            except tk.TclError:
                pass
        self._sbw_size = (self._px(self.SB_WIDE), max(400, self.winfo_height()))
        tk.Wm.geometry(win, f"{self._sbw_size[0]}x{self._sbw_size[1]}+{self.SB_OFF}+{self.SB_OFF}")
        self.sb_win = win
        body = ctk.CTkFrame(win, fg_color=NAVY, corner_radius=0)
        body.pack(fill="both", expand=True)
        W = self._sb_content(body, wide=True)
        self.lang_seg = W["lang"]
        wedge = tk.Frame(win, bg=LANG_LINE, highlightthickness=0, bd=0)
        tk.Place.place_configure(wedge, relx=1.0, x=-1, y=0, relheight=1, width=1)
        self.after_idle(lambda: tk.Misc.lift(wedge) if wedge.winfo_exists() else None)
        self.after(120, self._sbw_prepare)
        self.after(160, self._sb_align_heads)
        self._status_state = None
        self._set_status("checking")

    #: the width of the line in the narrow bar (a little wider than an entry tile)
    SB_RULE_W = 56

    def _sb_rule(self, parent, wide, pady, side=None):
        """The divider line in the menu.

        A line in one colour either vanishes on the navy background or looks
        like a scratch; this one fades at the ends and is brighter in the
        middle, so it is visible without cutting the menu in half. In the narrow
        bar it is short — the width of an entry tile, because the rest of the
        menu is clipped anyway.
        """
        h = max(2, self._px(2))
        cv = tk.Canvas(parent, height=h, highlightthickness=0, bd=0, bg=NAVY)
        if wide:
            cv.pack(fill="x", padx=(21, 18), pady=pady, **({"side": side} if side else {}))
        else:
            cv.configure(width=self._px(self.SB_RULE_W))
            cv.pack(anchor="w", padx=(15, 0), pady=pady,     # centred under the tile
                    **({"side": side} if side else {}))

        def draw(_e=None):
            try:
                w = cv.winfo_width()
                if w < 4:
                    return
                if getattr(cv, "_rule_w", None) == w:
                    return
                cv._rule_w = w
                cv.delete("all")
                for x in range(w):
                    t = x / (w - 1)
                    # 0 at the ends, 1 in the middle — the exponent makes the bright middle longer
                    k = 1.0 - abs(2.0 * t - 1.0) ** 1.8
                    cv.create_line(x, 0, x, h, fill=_mix(NAVY, RULE_HI, 0.12 + 0.88 * k))
            except tk.TclError:
                pass
        cv.bind("<Configure>", draw, add="+")
        self.after_idle(draw)
        return cv

    def _sb_content(self, parent, wide):
        """One set of menu items (the same layout in the bar and in the menu)."""
        S = {"nav": {}, "lbl": {}}
        head = ctk.CTkFrame(parent, fg_color="transparent")
        head.pack(fill="x", padx=(21, 8), pady=(18, 6))
        S["head"] = head
        ctk.CTkLabel(head, text="", image=self._icon46, width=46).pack(side="left")
        title = ctk.CTkFrame(head, fg_color="transparent")
        title.pack(side="left", padx=(26, 0))
        ctk.CTkLabel(title, text="GyraCore", font=_font(12, "bold"),
                     text_color="#CBBCF2").pack(anchor="w")
        ctk.CTkLabel(title, text="Primer Design", font=_font(19, "bold"),
                     text_color="#FFFFFF").pack(anchor="w")
        ctk.CTkLabel(title, text=f"wersja {APP_VERSION}", font=_font(11),
                     text_color="#A893DD").pack(anchor="w")
        self._sb_rule(parent, wide, pady=(10, 14))
        S["toggle"] = None                 # no arrow: the menu opens on hover
        # The bottom (the language, the status) is packed FIRST and from the bottom: it
        # always has its place, and the menu entries get the rest of the height. On a
        # short screen it is the entries that scroll, not the whole content that is squeezed.
        st = ctk.CTkFrame(parent, fg_color="transparent", height=64)
        st.pack(side="bottom", fill="x", padx=(20, 12), pady=(10, 16))
        st.pack_propagate(False)
        lr = ctk.CTkFrame(parent, fg_color="transparent", height=46)
        lr.pack(side="bottom", fill="x", padx=(20, 12), pady=(6, 2))
        lr.pack_propagate(False)
        if wide:
            S["lang"] = LangSwitch(lr, self._globe, i18n.LANG, self.set_language)
        else:
            # the narrow bar: only the language indicator (the switch is in the expanded
            # menu, which opens on hover)
            S["lang"] = ctk.CTkFrame(lr, width=48, height=46, corner_radius=14,
                                     fg_color=LANG_BG, border_width=1, border_color=LANG_LINE)
            S["lang"].pack_propagate(False)
            ctk.CTkLabel(S["lang"], text=i18n.LANG.upper(), image=self._globe,
                         compound="top", text_color="#E3DAFA", font=_font(11, "bold"),
                         fg_color="transparent").place(relx=0.5, rely=0.5, anchor="center")
        S["lang"].pack(side="left")
        # the line above the bottom part (language, status) — packed from the bottom, so
        # after "lr"
        self._sb_rule(parent, wide, pady=(0, 10), side="bottom")
        S["box"] = ctk.CTkFrame(st, fg_color=NAVY2, width=48, height=48, corner_radius=14,
                                border_width=2, border_color=NAVY2)
        S["box"].pack(side="left")
        S["box"].pack_propagate(False)
        # the dot is drawn, not the character "●": always round and of the same size,
        # whatever the system font
        S["dot"] = tk.Canvas(S["box"], width=22, height=22, highlightthickness=0, bd=0,
                             bg=NAVY2)
        S["dot_id"] = S["dot"].create_oval(3, 3, 19, 19, fill=STATUS_DOT["checking"],
                                           outline="")
        S["dot"].place(relx=0.5, rely=0.5, anchor="center")
        col = ctk.CTkFrame(st, fg_color="transparent")
        col.pack(side="left", padx=(20, 0), fill="y")
        ctk.CTkLabel(col, text="STATUS", font=_font(10, "bold"), text_color="#A893DD",
                     anchor="w").pack(anchor="w", pady=(6, 0))
        S["status"] = ctk.CTkLabel(col, text="Sprawdzam…", font=_font(15),
                                   text_color="#FFFFFF", anchor="w")
        S["status"].pack(anchor="w")
        # the area of the menu entries: from "Project" to "About", scrolled with the wheel
        items = ctk.CTkScrollableFrame(parent, fg_color="transparent", corner_radius=0)
        items._scrollbar.configure(width=8, fg_color=NAVY, button_color=NAVY2,
                                   button_hover_color=BRAND)
        items.pack(fill="both", expand=True)
        S["items"] = items
        # over the empty part of the list and over the canvas itself as well — otherwise
        # the wheel reached
        # CustomTkinter's default handler, which scrolls by those few pixels
        self._sb_wheel(items, items)
        self._sb_wheel(items._parent_canvas, items)
        labels = dict(self.NAV_ITEMS)
        under = {c for cs in self.NAV_CHILDREN.values() for c in cs}

        def add(parent, key, label, child=False):
            pill, lbl = self._sb_item(parent, self._nav_icons[key], label,
                                      lambda k=key: self.show(k), child=child)
            S["nav"][key], S["lbl"][key] = pill, lbl
            self._sb_wheel(pill, items)
            self._sb_wheel(lbl, items)

        for key, label in self.NAV_ITEMS:
            if key in under:
                continue                   # subordinate entries go under their parent
            add(items, key, label)
            kids = self.NAV_CHILDREN.get(key)
            if not kids:
                continue
            # a branch: a solid line on the left and indented, smaller tiles. The indent fits
            # in the narrow bar (88 px), so the nesting is visible with the menu collapsed too
            branch = ctk.CTkFrame(items, fg_color="transparent", height=1,
                                  corner_radius=0)
            branch.pack(fill="x", padx=(20, 12), pady=(0, 2))
            # height=1 przy kresce i pojemniku: pusta ramka CustomTkintera ma
            # 200 px by default, so the branch was 200 px tall with 84 px of content
            # and left about 58 px of emptiness above and below its children
            bar = ctk.CTkFrame(branch, fg_color=NAVY2, width=3, height=1, corner_radius=2)
            bar.pack(side="left", fill="y")
            holder = ctk.CTkFrame(branch, fg_color="transparent", height=1,
                                  corner_radius=0)
            holder.pack(side="left", fill="x", expand=True, padx=(8, 0))
            for w in (branch, bar, holder):
                self._sb_wheel(w, items)
            for ck in kids:
                add(holder, ck, labels.get(ck, ck), child=True)
        S["paint"] = {}
        self._sb_sets.append(S)
        return S

    def _sb_align_heads(self):
        """The header of the bar and of the expanded menu get the same height.

        In the bar the words "Primer Design" are clipped, in the menu they are
        fully visible — with other system fonts the two headers can come out of
        different heights, and then the list of entries jumps vertically on the
        mere hover of the cursor. We take the height of the taller one, so
        nothing is clipped."""
        heads = [S["head"] for S in self._sb_sets if S.get("head")]
        if len(heads) < 2:
            return
        try:
            self.update_idletasks()
            h = max(max(w.winfo_reqheight(), w.winfo_height()) for w in heads)
            for w in heads:
                w.configure(height=h)
                w.pack_propagate(False)
        except tk.TclError:
            pass

    def _sb_mirror(self, src):
        """What has been scrolled in one set of entries scrolls the other one too.

        The expanded menu and the narrow bar are two separate sets of the same
        entries. Without this, scrolling the menu did not move the bar, and the
        next time the menu opened it aligned itself to the bar — that is, it went
        back to the top after every click on an entry.
        """
        try:
            top = src.yview()[0]
        except tk.TclError:
            return
        for S in self._sb_sets:
            area = S.get("items")
            canvas = getattr(area, "_parent_canvas", None) if area is not None else None
            if canvas is None or canvas is src:
                continue
            try:
                canvas.yview_moveto(top)
            except tk.TclError:
                pass

    def _sb_sync_scroll(self):
        """Both lists of entries show the same place — otherwise opening the menu
        would scroll the list under the cursor."""
        sets = [S for S in self._sb_sets if S.get("items")]
        if len(sets) < 2:
            return
        try:
            top = sets[0]["items"]._parent_canvas.yview()[0]
            for S in sets[1:]:
                S["items"]._parent_canvas.yview_moveto(top)
        except (tk.TclError, IndexError, AttributeError):
            pass

    def _sbw_prepare(self):
        """The menu is ready off screen; on Windows it does not take the window's
        focus (the program's title bar does not flicker when the menu is
        clicked)."""
        win = getattr(self, "sb_win", None)
        if win is None or not win.winfo_exists():
            return
        try:
            if win.wm_state() != "normal":
                tk.Wm.geometry(win, f"{self._sbw_size[0]}x{self._sbw_size[1]}"
                                    f"+{self.SB_OFF}+{self.SB_OFF}")
                win.deiconify()            # shown off screen — it draws itself out of sight
        except tk.TclError:
            return
        if IS_WIN:
            try:
                import ctypes
                u = ctypes.windll.user32
                hwnd = u.GetParent(int(win.winfo_id())) or int(win.winfo_id())
                st = u.GetWindowLongW(hwnd, -20)
                u.SetWindowLongW(hwnd, -20, st | 0x08000000 | 0x00000080)  # NOACTIVATE|TOOLWINDOW
            except Exception:                                # noqa: BLE001
                pass
        if not getattr(self, "_sbw_bound", False):
            self._sbw_bound = True
            self.bind("<Configure>", self._sbw_sync, add="+")
            self.bind("<Configure>", self._resize_watch, add="+")
            self.bind("<Unmap>", lambda e=None: self._sb_close(suppress=False)
                      if e is None or e.widget is self else None, add="+")

    def _sbw_sync(self, e=None):
        """The height of the menu follows the window — the recomputation happens off
        screen, before the menu is shown."""
        if e is not None and e.widget is not self:
            return
        h = max(400, self.winfo_height())
        if h != self._sbw_size[1]:
            self._sbw_size = (self._sbw_size[0], h)
            if getattr(self, "_sb_collapsed", True):
                tk.Wm.geometry(self.sb_win, f"{self._sbw_size[0]}x{h}+{self.SB_OFF}+{self.SB_OFF}")
        if not getattr(self, "_sb_collapsed", True):
            self._sbw_place(True)

    def _sbw_place(self, show):
        win = self.sb_win
        if show:
            # the height is computed on every showing: after a window resize
            # one frozen at startup gave a different layout than the bar (the bottom
            # higher, the list shifted) — that is, exactly the "jumping" of the menu
            self._sbw_size = (self._px(self.SB_WIDE), max(400, self.winfo_height()))
        w, h = self._sbw_size
        w32 = win32()
        if show:
            self._sb_sync_scroll()
            if win.wm_state() != "normal":
                win.deiconify()
            x, y = self.winfo_rootx(), self.winfo_rooty()
            if w32 is not None:
                try:
                    w32.show_at(win, x, y, w, h)   # nad programem, bez aktywowania
                    return
                except Exception:                            # noqa: BLE001
                    pass
            tk.Wm.geometry(win, f"{w}x{h}+{x}+{y}")
        else:
            if w32 is not None:
                try:
                    w32.move(win, self.SB_OFF, self.SB_OFF)
                    return
                except Exception:                            # noqa: BLE001
                    pass
            tk.Wm.geometry(win, f"+{self.SB_OFF}+{self.SB_OFF}")

    def _px(self, v):
        """Logical width -> screen pixels (Windows scaling 125/150 %;
        CustomTkinter widgets scale themselves, plain Tk frames do not)."""
        try:
            return int(round(v * ctk.ScalingTracker.get_widget_scaling(self)))
        except Exception:                                    # noqa: BLE001
            return int(v)

    #: the slack below which "scrolling" is only the rounding of the height, not
#: the content
    SB_SLACK = 8

    def _sb_wheel(self, widget, area):
        """The mouse wheel over the menu scrolls the list of entries (and not the page
        beneath it).

        When all the entries fit, the wheel does nothing. The list is sometimes a
        few pixels taller than the window (the row heights are rounded when the
        screen is scaled) and then it could be "nudged" slightly up and down,
        which looked like a fault; below the SB_SLACK threshold we treat it as
        "everything is visible".
        """
        canvas = area._parent_canvas
        # ten sam ruch co na stronach programu, z odbiciem w drugim zestawie pozycji
        area._sm_sync = lambda a=area: self._sb_mirror(a._parent_canvas)

        def wheel(ev):
            try:
                over = area.winfo_reqheight() - canvas.winfo_height()
                if over > self.SB_SLACK:
                    ctk.CTkScrollableFrame._mouse_wheel_all(area, ev)
                elif canvas.yview()[0] > 0:
                    canvas.yview_moveto(0)             # after a resize: go back to the top
                self._sb_mirror(canvas)
            except tk.TclError:
                pass
            return "break"                             # nie oddajemy zdarzenia dalej
        for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            widget.bind(seq, wheel, add="+")

    #: what an entry takes besides its text: the outer padding, the icon tile and
    #: the gap between the tile and the text, plus room for the scrollbar
    SB_ITEM_CHROME = 20 + 48 + 24 + 8 + 12 + 12     # the last 12: room to spare

    def _sb_width_for_labels(self):
        """How wide the expanded menu has to be for its longest entry.

        A fixed width cut "Genotypowanie SNP" in half. Measuring the entries
        means a new one - or a longer translation - cannot be clipped either.
        Both languages are measured, so switching the language does not change
        the width of the window.
        """
        try:
            import tkinter.font as tkfont
            f = _font(14)
            measure = tkfont.Font(root=self, family=f.cget("family"),
                                  size=f.cget("size")).measure
            # both languages at once: otherwise the menu would change width when
            # the language is switched, and the window must not jump
            widest = max(max(measure(label), measure(i18n.EN.get(label, label)))
                         for _k, label in self.NAV_ITEMS)
        except (tk.TclError, ValueError):
            return type(self).SB_WIDE
        return max(type(self).SB_WIDE,
                   min(self.SB_WIDE_MAX, int(widest) + self.SB_ITEM_CHROME))

    def _sb_item(self, parent, image, label, command, tip=True, child=False):
        """A bar entry: a tile with an icon (always visible) + the label beside it.

        `child` — a subordinate entry (what belongs to a project): a smaller tile
        without an indent of its own, because the indent comes from the branch it
        sits in.
        """
        row = ctk.CTkFrame(parent, fg_color="transparent", height=40 if child else 44)
        row.pack(fill="x", padx=(0, 0) if child else (20, 12), pady=1 if child else 2)
        row.pack_propagate(False)
        user_cmd = command

        def command():
            user_cmd()                     # the menu stays open as long as the cursor is over it

        pill = ctk.CTkButton(row, text="", image=image, width=44 if child else 48,
                             height=38 if child else 40, corner_radius=10 if child else 12,
                             fg_color="transparent", hover_color=NAVY2, border_width=0,
                             command=command)
        pill.pack(side="left")
        lbl = ctk.CTkLabel(row, text=label, font=_font(13 if child else 14),
                           text_color="#E3DAFA", anchor="w", cursor="hand2")
        lbl.pack(side="left", padx=(18 if child else 24, 0), fill="x", expand=True)
        lbl.bind("<Button-1>", lambda _e=None: command())
        lbl.bind("<Enter>", lambda _e=None: pill.configure(
            fg_color=pill._hf_hover if getattr(pill, "_hf_hover", None) else NAVY2), add="+")
        lbl.bind("<Leave>", lambda _e=None: pill.configure(
            fg_color=getattr(pill, "_hf_fg", "transparent")), add="+")
        if tip:
            pill.bind("<Enter>", lambda _e=None, w=pill, t=label: self._tip_show(w, t), add="+")
            pill.bind("<Leave>", lambda _e=None: self._tip_hide(), add="+")
        return pill, lbl

    def _hover_tip(self, widget, text, delay=350):
        """A bubble with an explanation after the cursor rests on a widget."""
        state = {"job": None, "win": None}

        def hide(_e=None):
            if state["job"] is not None:
                try:
                    self.after_cancel(state["job"])
                except (ValueError, tk.TclError):
                    pass
                state["job"] = None
            win = state["win"]
            state["win"] = None
            if win is not None:
                try:
                    win.destroy()
                except tk.TclError:
                    pass

        def show():
            state["job"] = None
            try:
                win = tk.Toplevel(self)
                win.wm_overrideredirect(True)
                win.configure(bg=NAVY2)
                tk.Label(win, text=tr(text), bg=NAVY2, fg="#F2EDFF", padx=10, pady=6,
                         justify="left", wraplength=self._px(320),
                         font=(_font(11).cget("family"), -self._px(11))).pack()
                win.update_idletasks()
                x = widget.winfo_rootx()
                y = widget.winfo_rooty() - win.winfo_reqheight() - 6
                win.wm_geometry(f"+{max(0, x)}+{max(0, y)}")
                state["win"] = win
            except tk.TclError:
                state["win"] = None

        def enter(_e=None):
            hide()
            state["job"] = self.after(delay, show)

        widget.bind("<Enter>", enter, add="+")
        widget.bind("<Leave>", hide, add="+")
        widget.bind("<Button-1>", hide, add="+")
        widget.bind("<Destroy>", hide, add="+")

    # a hint with the name of the page (only in the collapsed bar)
    def _tip_show(self, widget, text):
        if True:                                   # the menu expands on hover
            return
        self._tip_hide()
        try:
            x = widget.winfo_rootx() + widget.winfo_width() + 8
            y = widget.winfo_rooty() + widget.winfo_height() // 2 - 15
            tip = tk.Toplevel(self)
            tip.wm_overrideredirect(True)
            tip.configure(bg=NAVY2)
            tk.Label(tip, text=tr(text), bg=NAVY2, fg="#FFFFFF", padx=10, pady=5,
                     font=("Segoe UI", 10, "bold")).pack()
            tip.wm_geometry(f"+{x}+{y}")
            self._tip = tip
        except tk.TclError:
            pass

    def _tip_hide(self):
        tip = getattr(self, "_tip", None)
        if tip is not None:
            try:
                tip.destroy()
            except tk.TclError:
                pass
            self._tip = None

    def set_language(self, lang):
        """A language change: saved in the settings and the window rebuilt (without a
        restart)."""
        if lang == i18n.LANG or lang not in i18n.LANGS \
                or getattr(self, "_rebuilding", False):
            return
        if self.busy:
            self.lang_seg.set(i18n.LANG.upper())
            messagebox.showinfo(APP_NAME, L(f"Trwa: {self.busy}", f"In progress: {self.busy}"))
            return
        i18n.set_lang(lang)
        self.cfg["lang"] = lang
        try:
            self._gene_texts[self._gene_mode] = self.genes.get("1.0", "end").strip()
            self.cfg["genes"] = self._gene_texts["refseq"]
            self.cfg["fasta_text"] = self._gene_texts["fasta"][:500000]
            self.cfg["dna_text"] = self._gene_texts.get("dna", "")[:500000]
            self.cfg["gene_input"] = self._gene_mode
        except Exception:                                    # noqa: BLE001
            pass
        save_settings(self.cfg)
        self._rebuild_ui()

    def _rebuild_ui(self):
        """The rebuild of the window (a language change) in this order:
        1) the loading screen (a separate window above the program) covers
           everything,
        2) only once it is drawn does the program rebuild itself — the spinner
           turns,
        3) when everything is ready (the menu as well), the loading screen
           disappears."""
        if getattr(self, "_rebuilding", False):
            return
        self._rebuilding = True
        self._tip_hide()
        self._sb_close(suppress=False)
        try:
            self._cover = RebuildCover(self, tr("Wczytywanie…"))
        except tk.TclError:
            self._cover = None
        self.after(80, self._rebuild_ui_now)         # draw the loading screen first

    def _cover_tick(self):
        for name in ("_cover", "_pcover"):
            cv = getattr(self, name, None)
            if cv is not None:
                cv.tick()

    def _rebuild_ui_now(self):
        try:
            self._rebuild_ui_inner()
        except tk.TclError as e:
            try:
                alive = bool(self.winfo_exists())
            except tk.TclError:
                alive = False
            if not alive:
                return                               # the window was closed meanwhile
            # an error while building a page — do not leave the loading screen forever
            import traceback
            traceback.print_exc()
            self._ui_ready = True
            self._drop_cover()
            messagebox.showerror(APP_NAME, f"{type(e).__name__}: {e}")
        except Exception as e:                       # noqa: BLE001
            import traceback
            traceback.print_exc()
            self._ui_ready = True
            self._drop_cover()
            messagebox.showerror(APP_NAME, f"{type(e).__name__}: {e}")
        finally:
            self._rebuilding = False
            # the old widgets and fonts are cleaned up here, in the window thread —
            # otherwise Python cleans them up incidentally in the worker thread, and every
            # Tk font must then wait for the window thread (downloading / designing after a
            # przez to wielokrotnie wolniejsze)
            self.after(300, gc.collect)

    def _page_keys(self):
        return [k for k, _b in self._page_builders()]

    def _drop_cover(self):
        try:
            self.update_idletasks()
        except tk.TclError:
            pass
        self._keep_current_on_top()
        self.after(300, self._build_pending_bg)
        cv, self._cover = getattr(self, "_cover", None), None
        if cv is not None:
            try:
                cv.destroy()
            except tk.TclError:
                pass

    SETTLE_QUIET, SETTLE_MIN, SETTLE_MAX = 0.3, 0.3, 4.0       # s

    def _note_configure(self, e=None):
        """Every layout change or redraw of a part of the program window (apart from
        the loading screen itself) pushes back the moment it "settles"."""
        if e is not None:
            try:
                top = str(e.widget.winfo_toplevel())
            except Exception:                                # noqa: BLE001
                return
            if top != str(self):                 # the loading screen, the menu window, the dialogs
                return
        self._last_cfg = time.time()

    def _finish_rebuild(self, t0=None):
        """The rebuild loading screen disappears once the window has "settled"."""
        self._settle(self._drop_cover, self.SETTLE_QUIET, self.SETTLE_MIN, self.SETTLE_MAX)

    def _settle(self, done, quiet_s, min_s, max_s, t0=None):
        """Calls done() when for quiet_s s no element of the program window has
        changed size or position (CustomTkinter cards draw themselves right after
        such changes) and at least min_s s have passed; at the latest after
        max_s s."""
        now = time.time()
        if t0 is None:
            t0 = now
            self._last_cfg = now
            if not getattr(self, "_cfg_watch", False):
                self._cfg_watch = True
                # layout changes only — we do not count draw events (Expose): with
                # double buffering on Windows the window refreshes itself without a break
                self.bind_all("<Configure>", self._note_configure, add="+")
        self._cover_tick()
        quiet = now - getattr(self, "_last_cfg", now) >= quiet_s
        if (quiet and now - t0 >= min_s) or now - t0 >= max_s:
            done()
            return
        self.after(40, lambda: self._settle(done, quiet_s, min_s, max_s, t0))

    # ── the cover over the card area (a page change, opening the results) ───────
    PAGE_QUIET, PAGE_MIN, PAGE_MAX = 0.15, 0.12, 2.5        # s

    def _content_rect(self):
        rw = self.sb_space.winfo_width()
        return (self.winfo_rootx() + rw, self.winfo_rooty(),
                self.winfo_width() - rw, self.winfo_height())

    def _covered_ui(self, fn, page="data"):
        """Changes the elements of page `page` under the "Loading..." cover, when that
        page is visible; when the window is not ready yet, the page is invisible
        or the cover is already there — at once."""
        if getattr(self, "_in_covered", False) or not getattr(self, "_ui_ready", False) \
                or getattr(self, "_rebuilding", False) or getattr(self, "_splash", None) \
                or getattr(self, "_pcover", None) is not None \
                or getattr(self, "current", None) != page:
            fn()
            return
        self._with_page_cover(fn)

    def _with_page_cover(self, fn):
        """fn() under the cover over the card area (the menu stays visible): the cover
        → fn() → the cards are recomputed → the cover disappears once everything
        is ready."""
        try:
            pc = RebuildCover(self, tr("Wczytywanie…"), rect=self._content_rect(),
                              icon=False, topmost=False)
        except tk.TclError:
            fn()
            return
        self._pcover = pc
        self._raise_dialogs()                          # open dialog windows above the cover
        if IS_WIN and not getattr(self, "_sb_collapsed", True):
            try:
                self._sbw_place(True)                  # the expanded menu above the cover
            except tk.TclError:
                pass

        def run():
            self._in_covered = True
            try:
                fn()
            except Exception:                        # noqa: BLE001
                import traceback
                traceback.print_exc()
            finally:
                self._in_covered = False
            self._settle(self._drop_pcover, self.PAGE_QUIET, self.PAGE_MIN, self.PAGE_MAX)
        self.after(40, run)                          # draw the cover first

    #: the share of a resize from which this is no longer a drag of the edge
    RESIZE_JUMP = 0.12

    def _resize_watch(self, e=None):
        """An abrupt window resize (maximizing, restoring, a resolution change) hides
        the card area under the cover until the layout has settled.

        Dragging the edge with the mouse does NOT get the cover: the changes are
        small and frequent, and a flickering cover would be worse than the
        recomputation itself. The boundary is set by RESIZE_JUMP — a jump of more
        than 12 % of the width or the height of the window.
        """
        if e is not None and getattr(e, "widget", None) is not self:
            return
        try:
            size = (self.winfo_width(), self.winfo_height())
        except tk.TclError:
            return
        last, self._res_size = getattr(self, "_res_size", None), size
        if last is None or size == last or min(size) < 200:
            return
        if (abs(size[0] - last[0]) <= max(80, last[0] * self.RESIZE_JUMP)
                and abs(size[1] - last[1]) <= max(60, last[1] * self.RESIZE_JUMP)):
            return                                   # dragging the edge
        if getattr(self, "_pcover", None) is not None or getattr(self, "_cover", None) \
                is not None or getattr(self, "_in_covered", False) \
                or getattr(self, "_rebuilding", False) or getattr(self, "_splash", None) \
                or not getattr(self, "_ui_ready", False):
            return                                   # the cover is already there, or a build is running
        try:
            self._pcover = RebuildCover(self, tr("Wczytywanie…"), rect=self._content_rect(),
                                        icon=False, topmost=False)
        except tk.TclError:
            return
        self._raise_dialogs()
        self._settle(self._drop_pcover, self.PAGE_QUIET, self.PAGE_MIN, self.PAGE_MAX)

    def _raise_dialogs(self):
        for w in self.winfo_children():
            try:
                if isinstance(w, (DialogBase, ProgressDialog)) and w.winfo_viewable():
                    w.lift()
            except tk.TclError:
                pass

    def _drop_pcover(self):
        pc, self._pcover = getattr(self, "_pcover", None), None
        if pc is not None:
            try:
                pc.destroy()
            except tk.TclError:
                pass
        nxt, self._pending_show = getattr(self, "_pending_show", None), None
        if nxt and nxt != getattr(self, "current", None):
            self.show(nxt)

    def _form_snapshot(self):
        """The state of the "Design" form (before the window is rebuilt)."""
        st = {}
        try:
            st["proj"] = self.proj.get()
            st["genes"] = self.genes.get("1.0", "end").rstrip("\n")
            st["gene_mode"] = self._gene_mode_value()
            texts = dict(self._gene_texts)
            texts[st["gene_mode"]] = st["genes"]
            st["gene_texts"] = texts
            st["intronless"] = bool(self.intronless.get())
            st["params"] = {k: e.get() for k, e in self.params.items()}
            st["lab"] = {k: e.get() for k, e in self.lab.items()}
            st["boxes"] = {k: getattr(self, k).get() for k in
                           ("ignore_pred", "require_spec", "snp_box", "probe_box", "recompute")
                           if hasattr(self, k)}
            st["profile"] = self.profile.get()
            st["material"] = self._material_value()
            st["detection"] = self._detection_value()
            st["probe_type"] = self._probe_type_value()
            st["modes"] = {k: v.get() for k, v in self.modes.items()}
        except (AttributeError, tk.TclError):
            pass
        return st

    def _form_restore(self, st):
        """Restores the state of the form after the window has been rebuilt (a new
        language)."""
        if not st:
            return
        try:
            for k, v in st.get("modes", {}).items():
                self.modes[k].set(v)
            self._mode_changed()
            self.profile.set(st.get("profile", self.profile.get()))
            self._set_material(st.get("material"))
            self._set_detection(st.get("detection"))
            self._set_probe_type(st.get("probe_type"))
            for group in ("params", "lab"):
                for k, v in st.get(group, {}).items():
                    e = getattr(self, group).get(k)
                    if e is not None:
                        e.delete(0, "end")
                        e.insert(0, v)
            for k, v in st.get("boxes", {}).items():
                w = getattr(self, k, None)
                if w is not None:
                    w.select() if v else w.deselect()
            self._probe_changed()
            if st.get("gene_texts"):
                self._gene_texts = dict(st["gene_texts"])
                key = next((k for k, v in self.GENE_INPUTS.items() if v == st.get("gene_mode")),
                           None)
                if key:
                    self.gene_input.set(key)
                self._gene_mode = st.get("gene_mode", "refseq")
                self.intronless.select() if st.get("intronless") else self.intronless.deselect()
                self._gene_input_changed(swap=False)
            if "genes" in st:
                self._set_genes(st["genes"])
            if "proj" in st:
                self.proj.set(st["proj"])
                self._project_info()
        except (AttributeError, tk.TclError, KeyError):
            pass

    def _rebuild_ui_inner(self):
        form = self._form_snapshot()
        page = getattr(self, "current", "design")
        res_dir, sel = self.results_dir, self.sel_gene
        sel_idx = self.results.index(sel) if sel in self.results else 0
        ds_last = getattr(self, "_ds_last", None)
        self._ui_ready = False
        for w in list(self.winfo_children()):
            if isinstance(w, (ctk.CTkFrame, tk.Frame)):
                w.destroy()
            self._cover_tick()
        self.results, self.sel_gene = [], None
        self._ds_last, self._ds_running = None, False
        self._build(lazy=True)                 # the static pages will be built in the background
        self.current = None
        self._cover_tick()
        if self.checks:
            self._render_checks()
            self._cover_tick()
        if ds_last is not None:
            self._on_data_status((ds_last, False))
            self._cover_tick()
        # The projects are read again whatever happened before. They used to be read
        # only when results had been loaded, so after a language switch with none
        # open the list on the Design page and the one in "Results" kept whatever
        # they held before the window was rebuilt.
        self.refresh_projects()
        self._cover_tick()
        if res_dir and os.path.isdir(res_dir):
            self.load_results(res_dir)         # the results are loaded once (2x before)
            if self.results and sel_idx:
                self.select_gene(min(sel_idx, len(self.results) - 1))
            self._cover_tick()
        self._form_restore(form)
        self._cover_tick()
        self._show_page(page if page in self._page_keys() else "design")
        self._ui_ready = True
        self._sbw_prepare()
        self._finish_rebuild()

    # ── ekran startowy ────────────────────────────────────────────────────────
    def _splash_step(self, frac, text=None, paint=True):
        self._cover_tick()
        sp = getattr(self, "_splash", None)
        if sp is None:
            return
        try:
            sp.step(frac, text)
            if paint:
                sp.paint()
        except tk.TclError:
            pass

    def _prerender(self):
        """Windows: the window is mapped as fully transparent, so that all the cards
        draw themselves before the user sees them."""
        if not IS_WIN:
            return
        try:
            self.attributes("-alpha", 0.0)
            self.deiconify()
            self._maximize_now()               # jeszcze niewidoczne: bez przeskoku
            self._settle_layout()              # the texts re-wrap while still invisible
            win_double_buffer(self)
        except tk.TclError:
            pass

    def _loaded(self):
        if not self.checks:
            return False
        return getattr(self, "_ds_last", None) is not None

    def _splash_wait(self):
        if getattr(self, "_splash", None) is None:
            return
        waited = time.time() - self._t_start
        if self.checks:
            self._splash_step(0.85, "Sprawdzam dane i bazy…", paint=False)
        if self._loaded() or waited > 45:
            self._splash_step(1.0, "Gotowe", paint=False)
            self.after(350, self._reveal_window)
            return
        self.after(120, self._splash_wait)

    def _settle_layout(self, rounds: int = 3):
        """Lets the widgets finish answering the window's final size.

        A resize reaches them as a <Configure> event, and every text that wraps
        to the width re-wraps in the handler - which runs later, from the event
        loop. Done after the window is on the screen, that is the start-up jump:
        the footer went from two lines to one and the content stepped down 14 px
        in front of the user. Here it happens while nothing is visible yet.
        """
        for _ in range(rounds):
            try:
                self.update_idletasks()
                self.update()
                self._flush_wraps()
            except tk.TclError:
                return

    def _flush_wraps(self):
        """Applies every text re-wrap that is still waiting on its timer.

        fitwrap puts the change off by WRAP_IDLE ms on purpose, so that dragging
        the window edge does not re-wrap on every pixel of width. At start-up
        that delay landed after the window was already on the screen - which is
        the jump: the footer went from two lines to one and the content below it
        stepped down. Here the waiting ones are applied while nothing is visible.
        """
        def walk(w):
            if getattr(w, "_hf_job", None) is not None:
                try:
                    w.after_cancel(w._hf_job)
                except (tk.TclError, ValueError):
                    pass
                w._hf_job = None
                want = getattr(w, "_hf_want", None)
                if want is not None and getattr(w, "_hf_wrap", None) != want:
                    w._hf_wrap = want
                    try:
                        w.configure(wraplength=want)
                    except tk.TclError:
                        pass
            for child in w.winfo_children():
                walk(child)
        try:
            walk(self)
        except tk.TclError:
            pass

    def _reveal_window(self):
        # The expanded menu is made ready BEFORE the window is shown, not 200 ms
        # after it: it draws itself off screen either way, and waiting meant the
        # first clicks met a menu that had not loaded yet.
        self._sbw_prepare()
        self.after(200, self._sbw_prepare)       # a second try if the first was too early
        self.after(400, self._install_restore_guard)
        # a maximized window knows the work area of the screen (the taskbar) — the
        # dialog windows compute their size from it, so that they fit
        self.after(700, lambda: remember_work_area(self))
        sp, self._splash = getattr(self, "_splash", None), None
        try:
            # the position in the middle of the screen is set BEFORE the window becomes visible
            # (bez przeskoku po pokazaniu)
            if getattr(self, "_home_xy", None):
                tk.Wm.geometry(self, "+%d+%d" % self._home_xy)
            self.update_idletasks()
            if IS_WIN:
                # the last word on the layout BEFORE anything is seen: a re-wrap
                # still sitting on its timer would otherwise land on screen
                self._settle_layout()
                self.attributes("-alpha", 1.0)   # the window is already drawn (invisible)
                # the layered style has done its job — without removing it every
                # redraw of the window would go through the system compositor
                self.after(300, lambda: win_drop_layered(self))
            else:
                self._maximize_now()             # before showing: no jump
                self._settle_layout()            # and the texts re-wrap while unseen
                self.deiconify()
            self.lift()
        except tk.TclError:
            pass
        # the splash screen disappears at the same moment — a swap with no overlap
        if sp is not None:
            try:
                sp.destroy()
            except tk.TclError:
                pass
        try:
            self.focus_force()
        except tk.TclError:
            pass
        if _MIGRATION.get("online_dropped"):
            self.after(600, self._say_online_gone)

    def _say_online_gone(self):
        """Once, for the people who computed straight from NCBI: that mode is gone."""
        messagebox.showinfo(APP_NAME, tr(
            "Program nie pobiera już transkryptów wprost z NCBI w trakcie projektowania "
            "(tryb „NCBI online”). Startery projektuje się teraz tylko na danych "
            "pobranych na dysk — dzięki temu wynik da się powtórzyć na tym samym "
            "wydaniu adnotacji, a specyficzność sprawdzić programem BLAST+ względem "
            "całego transkryptomu.\n\nPobierz organizm na stronie „Dane i bazy” "
            "(przycisk „Pobierz dane”). Adres e-mail i klucz API NCBI nie są już "
            "potrzebne — program usunął je z ustawień."))

    # ── restoring the window from the taskbar without flicker (Windows) ────────
    def _install_restore_guard(self):
        """After a minimized window is restored, Windows asks for every element to be
        drawn again, and Tk does it one by one — the flicker is visible. So the
        window is hidden on minimizing (fully transparent), after restoring it
        draws itself invisible and is shown only once fully drawn."""
        if not IS_WIN or getattr(self, "_rg_bound", False):
            return
        self._rg_bound = True
        self.bind("<Unmap>", self._rg_unmap, add="+")
        self.bind("<Map>", self._rg_map, add="+")

    def _rg_alpha(self, a):
        """Window transparency through Win32 — the window stays a layered window
        (removing that style would force the whole window to be redrawn)."""
        try:
            import ctypes
            u = ctypes.windll.user32
            hwnd = u.GetParent(int(self.winfo_id())) or int(self.winfo_id())
            st = u.GetWindowLongW(hwnd, -20)
            if not st & 0x00080000:                              # WS_EX_LAYERED
                u.SetWindowLongW(hwnd, -20, st | 0x00080000)
            u.SetLayeredWindowAttributes(hwnd, 0, int(a), 0x2)   # LWA_ALPHA
            return True
        except Exception:                                        # noqa: BLE001
            return False

    def _rg_unmap(self, e):
        if e.widget is not self or getattr(self, "_rg_hidden", False):
            return
        try:
            if self.wm_state() == "iconic" and self._rg_alpha(0):
                self._rg_hidden = True
        except tk.TclError:
            pass

    def _rg_map(self, e):
        if e.widget is not self or not getattr(self, "_rg_hidden", False):
            return

        def step(n):
            try:
                self.update_idletasks()               # dorysuj wszystko, co czeka
            except tk.TclError:
                return
            if n > 0:
                self.after(35, lambda: step(n - 1))
                return
            self._rg_hidden = False
            self._rg_alpha(255)
        self.after(20, lambda: step(5))               # ok. 0,2 s — okno niewidoczne

    # ── the slide-out menu (the overlay) ──────────────────────────────────────
    SB_POLL_MS = 70
    SB_OPEN_TICKS, SB_CLOSE_TICKS = 2, 3          # ok. 0,14 s / 0,21 s

    def _sb_pointer_zone(self):
        """What the cursor is over: "rail" (the narrow bar), "menu" (the expanded
        menu) or None. Checked directly (winfo_containing) — it works regardless
        of the mouse-move events, which Windows does not always pass on (e.g.
        after switching windows or right after startup). When another window is
        above the program, the result is None."""
        w32 = win32()
        if w32 is not None:
            try:
                px, py, top = w32.top_at_cursor()
                if not top:
                    return None
                win = getattr(self, "sb_win", None)
                if win is not None and top == w32.top_of(win):
                    return "menu"
                if top == w32.top_of(self) and \
                        0 <= px - self.winfo_rootx() < self._px(self.SB_NARROW) and \
                        0 <= py - self.winfo_rooty() < self.winfo_height():
                    return "rail"
                return None
            except Exception:                                # noqa: BLE001
                pass                                         # zapasowo: przez Tk
        try:
            px, py = self.winfo_pointerxy()
            w = self.winfo_containing(px, py)
            if w is None:
                return None
            top = str(w.winfo_toplevel())
            win = getattr(self, "sb_win", None)
            if win is not None and top == str(win):
                return "menu"
            if top == str(self) and 0 <= px - self.winfo_rootx() < self._px(self.SB_NARROW):
                return "rail"
        except (tk.TclError, KeyError, AttributeError):
            return None
        return None

    def _sb_poll(self):
        try:
            if not getattr(self, "_rebuilding", False) and getattr(self, "_ui_ready", False) \
                    and getattr(self, "_splash", None) is None:
                zone = self._sb_pointer_zone()
                if getattr(self, "_sb_collapsed", True):
                    self._sb_in_ticks = getattr(self, "_sb_in_ticks", 0) + 1 \
                        if zone == "rail" else 0
                    if self._sb_in_ticks >= self.SB_OPEN_TICKS:
                        self._sb_in_ticks = 0
                        self._sb_open()
                else:
                    self._sb_out_ticks = 0 if zone in ("rail", "menu") else \
                        getattr(self, "_sb_out_ticks", 0) + 1
                    if self._sb_out_ticks >= self.SB_CLOSE_TICKS:
                        self._sb_out_ticks = 0
                        self._apply_sidebar(True)
        finally:
            try:
                self.after(self.SB_POLL_MS, self._sb_poll)
            except tk.TclError:
                pass

    def _sb_open(self):
        self._sb_out_ticks = 0
        self._apply_sidebar(False)

    def _sb_close(self, suppress=True):
        if not getattr(self, "_sb_collapsed", True):
            self._apply_sidebar(True)

    def toggle_sidebar(self):
        if getattr(self, "_rebuilding", False):
            return
        if self._sb_collapsed:
            self._sb_open()
        else:
            self._sb_close()

    def _apply_sidebar(self, collapsed, width=True):
        """The menu expanded = the ready window moved over the bar; collapsed = off
        screen. The content of the program and the bar do not change at all."""
        if collapsed == getattr(self, "_sb_collapsed", True) and width:
            return
        self._sb_collapsed = collapsed
        try:
            self._sbw_place(not collapsed)
        except tk.TclError:
            pass

    def _set_status(self, state):
        """state: checking | ready | missing (changed only when it differs)"""
        if state == getattr(self, "_status_state", None):
            return
        text, bg, line = {"checking": ("Sprawdzam…", NAVY2, NAVY2),
                          "ready": ("Gotowy do pracy", NAVY2, NAVY2),
                          "missing": ("Brakuje elementów", ALERT, ALERT_LINE)}[state]
        self._status_state = state
        dot = STATUS_DOT[state]
        for S in self._sb_sets:
            S["status"].configure(text=text, text_color="#FFD2DE" if state == "missing"
                                  else "#FFFFFF")
            S["box"].configure(fg_color=bg, border_color=line)
            try:
                S["dot"].configure(bg=bg)
                S["dot"].itemconfigure(S["dot_id"], fill=dot)
            except tk.TclError:
                pass

    def _set_problem(self, key, flag):
        self._problems[key] = bool(flag)
        self._paint_nav()
        if any(self._problems.values()):
            self._set_status("missing")
        elif self.checks:
            self._set_status("ready")

    def _paint_nav(self):
        """The colours of the menu entries. An element is changed only when its state
        (selected / unavailable / ordinary) has really changed — without a
        needless redraw on every page change."""
        cur = getattr(self, "current", None)
        for S in self._sb_sets:
            for k, b in S["nav"].items():
                # the state also includes the lock: otherwise, after a project was opened, the
                # labels would stay dimmed, because the element "has not changed"
                state = ("bad" if self._problems.get(k, False) else "ok",
                         k == cur,
                         k in self.PROJECT_PAGES and not self.project_open())
                if S["paint"].get(k) == state:
                    continue
                S["paint"][k] = state
                lbl = S["lbl"][k]
                bad, sel = state[0] == "bad", state[1]
                sz = 13 if k in self._nav_under else 14      # the subordinate entries are smaller
                if bad:
                    b.configure(fg_color=ALERT_SEL if sel else ALERT, hover_color=ALERT_H,
                                border_width=1, border_color=ALERT_LINE)
                    b._hf_hover, b._hf_fg = ALERT_H, ALERT_SEL if sel else ALERT
                    lbl.configure(text_color="#FFB4C8", font=_font(sz, "bold"))
                else:
                    b.configure(fg_color=BRAND if sel else "transparent",
                                hover_color=BRAND_H if sel else NAVY2, border_width=0)
                    b._hf_hover = BRAND_H if sel else NAVY2
                    b._hf_fg = BRAND if sel else "transparent"
                    lbl.configure(text_color="#FFFFFF" if sel else "#E3DAFA",
                                  font=_font(sz, "bold" if sel else "normal"))
                # without a project the tools are locked: a dimmed label AND icon
                locked = state[2]
                if locked:
                    lbl.configure(text_color="#6B5E93")
                if k in self._nav_icons_dim:
                    b.configure(image=self._nav_icons_dim[k] if locked
                                else self._nav_icons[k])

    # ── aktualizacje programu ────────────────────────────────────────────────
    def _update_at_start(self):
        """Once a day, in the background: when there is nothing new or no network —
        without a word."""
        try:
            from gyracore_primer.system import update
            if update.due(self.cfg):
                self._check_app_update(quiet=True)
        except Exception:                                    # noqa: BLE001
            pass

    def _update_where(self):
        """Under the button: where the program will take the update from (or why it
        will not)."""
        try:
            from gyracore_primer.system import update
            src = update.origin()
            if src:
                self.upd_msg.configure(text=L(
                    f"Ta kopia pochodzi z {src['owner']}/{src['repo']} (gałąź "
                    f"{src['branch']}). Wersja programu: {APP_VERSION}.",
                    f"This copy comes from {src['owner']}/{src['repo']} (branch "
                    f"{src['branch']}). Program version: {APP_VERSION}."), text_color=MUTED)
            else:
                self.upd_msg.configure(text=L(
                    f"Wersja zainstalowana ({APP_VERSION}). Nowszą program pobierze ze "
                    "strony wydań — instaluje się ją na starej, bez utraty ustawień "
                    "i projektów.",
                    f"Installed version ({APP_VERSION}). A newer one is downloaded from "
                    "the releases page and installed over the old one, without losing "
                    "settings or projects."), text_color=MUTED)
        except (AttributeError, tk.TclError):
            pass

    def _save_update_pref(self):
        self.cfg["check_updates"] = bool(self.upd_auto.get())
        save_settings(self.cfg)

    def _check_app_update(self, quiet=False):
        """Asks the repository for the version number. quiet: at startup — without
        messages when there is no network or nothing new."""
        if getattr(self, "_upd_running", False):
            return
        self._upd_running = True
        if not quiet:
            try:
                self.upd_btn.configure(state="disabled")
                self.upd_msg.configure(text=tr("Sprawdzam…"), text_color=MUTED)
            except (AttributeError, tk.TclError):
                pass

        def work():
            from gyracore_primer.system import update
            self.q.put(("app_update", (update.check(), quiet)))
        threading.Thread(target=work, daemon=True).start()

    def _on_app_update(self, data):
        from gyracore_primer.system import update
        info, quiet = data
        self._upd_running = False
        update.mark_checked(self.cfg)
        save_settings(self.cfg)
        try:
            self.upd_btn.configure(state="normal")
        except (AttributeError, tk.TclError):
            pass
        if not info.get("ok"):
            if not quiet:
                self._upd_text(L(f"Nie udało się sprawdzić: {info.get('error', '')}",
                                 f"Could not check: {info.get('error', '')}"), WARN)
            return
        ver = str(info.get("version", ""))
        if not info.get("newer"):
            self._upd_text(L(f"Masz najnowszą wersję ({APP_VERSION}).",
                             f"You have the newest version ({APP_VERSION})."), OK)
            return
        blocked = [str(x) for x in (info.get("blocked") or [])]
        self._upd_text(
            L(f"Dostępna jest wersja {ver}. Aktualizacja wstrzymana: " + " ".join(blocked),
              f"Version {ver} is available. The update is on hold: " + " ".join(blocked))
            if blocked else
            L(f"Dostępna jest wersja {ver}.", f"Version {ver} is available."),
            BAD if blocked else WARN)
        if quiet and update.skipped(self.cfg, ver):
            return                       # the user has already said they do not want this one
        # the modal window is opened OUTSIDE the queue handling: wait_window would stop
        # the queue from being emptied for the whole time the window is open
        self.after(10, lambda: self._ask_update(info))

    def _upd_text(self, text, color=MUTED):
        try:
            self.upd_msg.configure(text=text, text_color=color)
        except (AttributeError, tk.TclError):
            pass

    def _ask_update(self, info):
        """Okno z opisem zmian; aktualizacja dopiero po zgodzie."""
        from gyracore_primer.system import update
        if self.busy:
            return                       # we do not bother anyone while something is being computed
        dlg = UpdateDialog(self, info)
        self.wait_window(dlg)
        ver = str(info.get("version", ""))
        if dlg.result == "skip":
            update.skip(self.cfg, ver)
            save_settings(self.cfg)
            self._upd_text(L(f"Wersja {ver} pominięta.", f"Version {ver} skipped."))
            return
        if dlg.result == "folder":
            env.open_path(HERE)
            return
        if dlg.result != "update":
            return
        if not info.get("can_pull", True):
            self._open_url(str(info.get("page") or update.releases_url()))
            self._upd_text(L("Nowa wersja instaluje się na starej — ustawienia, projekty "
                             "i pobrane dane zostają na miejscu.",
                             "The new version installs over the old one — settings, "
                             "projects and downloaded data stay where they are."))
            return
        stop = update.blockers()
        if stop:
            self._upd_text(tr(" ".join(stop)), BAD)
            return
        self._do_update(ver)

    def _do_update(self, ver):
        from gyracore_primer.system import update
        self._upd_text(L("Aktualizuję…", "Updating…"))
        ok, out = update.pull()
        if not ok:
            messagebox.showerror(APP_NAME, tr("Aktualizacja nie powiodła się:") + "\n\n" + out)
            self._upd_text(L("Aktualizacja nie powiodła się.", "The update failed."), BAD)
            return
        now = update.installed_version()
        self._upd_text(L(f"Zaktualizowano do {now}. Uruchom program ponownie.",
                         f"Updated to {now}. Restart the program."), OK)
        if messagebox.askyesno(APP_NAME, tr(
                f"Zaktualizowano do wersji {now}.\n\nNowa wersja zacznie działać po "
                "ponownym uruchomieniu programu. Uruchomić teraz ponownie?")):
            self._restart()

    def _restart(self):
        """Starts the program afresh and closes this process (new code is loaded only
        at startup)."""
        try:
            args = [sys.executable, "-m", "gyracore_primer.gui.app"] \
                if not getattr(sys, "frozen", False) else [sys.executable]
            main = os.path.join(HERE, "main.py")
            if os.path.isfile(main):
                args = [sys.executable, main]
            proc.popen(args, cwd=HERE, close_fds=True)
        except Exception as e:                                   # noqa: BLE001
            messagebox.showerror(APP_NAME, tr("Nie udało się uruchomić ponownie: ") + str(e))
            return
        self._close(force=True)

    # ── the footer: privacy and the disclaimer ────────────────────────────────
    def _build_footer(self):
        ft = ctk.CTkFrame(self.main, fg_color="transparent")
        ft.grid(row=2, column=0, sticky="ew", padx=24, pady=(0, 10))
        ctk.CTkFrame(ft, fg_color=LINE, height=1, corner_radius=0).pack(fill="x", pady=(0, 6))
        row = ctk.CTkFrame(ft, fg_color="transparent")
        row.pack(fill="x")
        # the legal links go from the right edge
        for txt, sect in (("Wyłączenie odpowiedzialności", "disclaimer"),
                          ("Znaki towarowe", "trademarks"),
                          ("Polityka prywatności", "privacy")):
            lk = ctk.CTkLabel(row, text=txt, font=_font(11, "bold"), text_color=BRAND_LIGHT,
                              cursor="hand2")
            lk.pack(side="right", padx=(14, 0))
            lk.bind("<Button-1>", lambda _e=None, sc=sect: self._open_legal(sc))
        fitwrap(ctk.CTkLabel(row, text=f"© 2026 {APP_NAME} {APP_VERSION}  ·  Wyniki in silico — "
                                       "wymagają walidacji laboratoryjnej; twórca programu nie "
                                       "ponosi odpowiedzialności za wyniki eksperymentów.",
                             font=_font(11), text_color=MUTED, anchor="w", justify="left",
                             wraplength=300)).pack(side="left", fill="x", expand=True)

    def _loader(self):
        ld = getattr(self, "_ldr", None)
        if ld is None or not ld.winfo_exists():
            ld = self._ldr = Loader(self)
        return ld

    def _uncover_when_drawn(self, delay=40):
        """Removes the cover once the event loop has redrawn all the cards."""
        def done():
            try:
                self.update_idletasks()
            except tk.TclError:
                pass
            self._loader().uncover()
        self.after(delay, done)

    def show(self, key):
        if getattr(self, "current", None) == key:
            return
        if key in self.PROJECT_PAGES and not self.project_open():
            # without a project the result would have nowhere to land — we point to the project page
            self._project_hint = key
            if getattr(self, "current", None) != "project":
                self.show("project")
            self._project_msg(tr("Najpierw utwórz projekt albo otwórz istniejący — "
                                 "analizy zapisują się w projekcie."), ok=False)
            return
        if getattr(self, "_in_covered", False) or not getattr(self, "_ui_ready", False) \
                or getattr(self, "_rebuilding", False) or getattr(self, "_splash", None):
            self._show_page(key)                     # already under the cover / at startup
            return
        if getattr(self, "_pcover", None) is not None:
            self._pending_show = key                 # clicked meanwhile — after the cover
            return
        self._with_page_cover(lambda: self._show_page(key))

    def _show_page(self, key):
        """All the pages are built in the page container; a page change only moves the
        chosen one into the container and the previous one out of it."""
        if key != "about":
            self._clear_ref_highlight()      # the highlighted source — for the page change
        self._ensure_page(key)
        self.current = key
        self._place_pages()
        self._paint_nav()
        if key in self.TOOL_PAGES:
            self.refresh_tool_gates()     # whether this tool has anything to compute from
        if key in runs.STANDALONE:
            # the project may have appeared or disappeared since this page was built
            self._run_refresh(key, covered=False)
        if key in self.DATA_TOOLS:
            self._tool_data_refresh(key)      # the library and the project may have changed
        if key == "pdata":
            self._pdata_fill()
        if key == "data" and not self.busy and getattr(self, "_ds_last", None) is None \
                and not getattr(self, "_ds_running", False):
            self.refresh_data_status()
        if key == "results" and hasattr(self, "proj"):
            self.refresh_projects()
            if not self.results and not getattr(self, "_res_root", ""):
                self._open_project_current()

    def _update_banner(self):
        """The bar above the content — nothing lands here: what is missing is told by
        the "Environment" page and by the tool it concerns."""
        for w in self.banner.winfo_children():
            w.destroy()

    # ══════════════════════════════════════════════════════════════════════════
    #  STRONA: PROJEKTOWANIE
    # ══════════════════════════════════════════════════════════════════════════
    # ══════════════════════════════════════════════════════════════════════════
    #  STRONA: PROJEKT
    # ══════════════════════════════════════════════════════════════════════════
    def _start_page(self):
        """The first page after startup.

        With projects — the "Project" page, because work starts with choosing a
        project. With no project at all the projects window is empty and explains
        nothing; then the better entrance is "About": what the program does, what
        it does not do and on what terms we make it available.
        """
        try:
            return projects.start_page(self._projects_base())
        except (AttributeError, tk.TclError):
            return "project"

    def project_open(self) -> bool:
        """A project is open only as long as its folder still exists — a deleted one
        (also from outside the program) must not unlock the tools."""
        path = getattr(self, "project_path", "")
        return bool(path) and os.path.isdir(path)

    def _project_close(self):
        """Closes the current project: the tools go back to locked, and the name
        disappears from the settings, so that it does not come back at the next
        startup."""
        self.project_path, self.project_name = "", ""
        self.cfg.pop("project", None)
        try:
            save_settings(self.cfg)
        except OSError:
            pass
        self._paint_nav()
        if hasattr(self, "project_list"):
            self._project_refresh()

    def _page_project(self, p):
        """The entrance to the program: the name of a new project or the choice of an
        existing one.

        The project owns all the analyses — primers, oligos, cloning, Sanger, SNP,
        methylation and dPCR. That is why it is created before anything is
        computed, not after. The program does not invent the names: a year later
        it should still be clear what the project was about.
        """
        p.grid_columnconfigure(0, weight=2, uniform="pj")
        p.grid_columnconfigure(1, weight=3, uniform="pj")
        p.grid_rowconfigure(1, weight=1)
        hdr = ctk.CTkFrame(p, fg_color="transparent")
        hdr.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        ctk.CTkLabel(hdr, text="Projekt", font=_font(24, "bold"), text_color=INK).pack(
            side="left")
        self.project_pill = Pill(hdr, "brak projektu", "bad")
        self.project_pill.pack(side="left", padx=(12, 0))

        left = ctk.CTkScrollableFrame(p, fg_color="transparent")
        left.grid(row=1, column=0, sticky="nsew", padx=(0, 12))

        c = Card(left, "Nowy projekt", "Nazwa powinna mówić, czego projekt dotyczy — "
                                       "pojawi się w raportach i w nazwie folderu.")
        c.pack(fill="x", pady=(0, 12))
        row = ctk.CTkFrame(c, fg_color="transparent")
        row.pack(fill="x", padx=18, pady=(12, 6))
        self.project_new = ctk.CTkEntry(row, height=34, font=_font(13),
                                        placeholder_text="np. Ekspresja GAPDH w wątrobie")
        self.project_new.pack(side="left", fill="x", expand=True)
        self.project_new.bind("<Return>", lambda _e=None: self._project_create())
        primary_button(row, "Utwórz", self._project_create, width=120).pack(side="left",
                                                                            padx=(8, 0))
        self.project_msg = ctk.CTkLabel(c, text="", font=_font(12), text_color=MUTED,
                                        anchor="w", justify="left", wraplength=320)
        self.project_msg.pack(fill="x", padx=18, pady=(0, 14))
        fitwrap(self.project_msg)
        autowrap(self.project_msg, c)

        c2 = Card(left, "Folder projektów", "Tu powstają foldery projektów z wynikami "
                                            "i raportami.")
        c2.pack(fill="x", pady=(0, 12))
        row = ctk.CTkFrame(c2, fg_color="transparent")
        row.pack(fill="x", padx=18, pady=(12, 14))
        self.project_base = ctk.CTkEntry(row, height=30, font=_font(11))
        self.project_base.insert(0, self._projects_base())
        self.project_base.pack(side="left", fill="x", expand=True)
        ghost_button(row, "Wybierz…", self._project_pick_base, width=110).pack(side="left",
                                                                               padx=(8, 0))

        right = ctk.CTkFrame(p, fg_color="transparent")
        right.grid(row=1, column=1, sticky="nsew")
        right.grid_rowconfigure(0, weight=1)
        right.grid_columnconfigure(0, weight=1)
        c3 = Card(right, "Otwórz projekt", "Kliknij projekt, żeby go otworzyć. Liczby mówią, "
                                           "ile jest w nim genów i analiz.")
        c3.grid(row=0, column=0, sticky="nsew")
        self.project_list = ctk.CTkScrollableFrame(c3, fg_color="transparent")
        self.project_list.pack(fill="both", expand=True, padx=8, pady=(8, 10))
        self._project_refresh()

    # ── stan projektu ────────────────────────────────────────────────────────
    def _project_msg(self, text, ok=True):
        try:
            self.project_msg.configure(text=text, text_color=(MUTED if ok else BAD))
        except (AttributeError, tk.TclError):
            pass

    def _project_pick_base(self):
        d = filedialog.askdirectory(parent=self, title=tr("Folder projektów"),
                                    initialdir=self._projects_base())
        if not d:
            return
        self.cfg["outdir"] = d
        try:
            self.project_base.delete(0, "end")
            self.project_base.insert(0, d)
            self.outdir.delete(0, "end")
            self.outdir.insert(0, d)
        except (AttributeError, tk.TclError):
            pass
        self._project_refresh()

    def _project_create(self):
        name = ""
        try:
            name = self.project_new.get().strip()
        except (AttributeError, tk.TclError):
            pass
        if not name:
            self._project_msg("Wpisz nazwę projektu.", ok=False)
            return
        try:
            path = projects.create(self._projects_base(), name)
        except (ValueError, OSError) as e:
            self._project_msg(f"{e}", ok=False)
            return
        try:
            self.project_new.delete(0, "end")
        except (AttributeError, tk.TclError):
            pass
        self._project_use(path, name, created=True)

    def _data_now(self):
        """The data the program has set at this moment — for the comparison with the
        project."""
        return projects.data_binding(self._org(), dict(self.cfg),
                                    organisms.data_version(self._org()))

    def _apply_project_data(self, data):
        """Switches the program to the data the project was computed on."""
        org = data.get("org") or {}
        if org.get("name"):
            self._set_organism(dict(org))
        # the organism profile has its own remembered paths; the project points to specific
        for key, k2 in (("local_folder", "folder"), ("local_index", "index"),
                        ("blast_db", "blast_db"), ("genome_db", "genome_db")):
            val = data.get(k2)
            if val:
                self.cfg[key] = val
        self.cfg.setdefault("org_paths", {})[self._org_key()] = \
            {k: self.cfg.get(k, "") for k in self.PATH_KEYS}
        save_settings(self.cfg)
        try:
            self.data_dir.delete(0, "end")
            self.data_dir.insert(0, self.cfg.get("local_folder", ""))
            for key, e in self.db_entries.items():
                e.delete(0, "end")
                e.insert(0, self.cfg.get(key, ""))
            self._mark_fields()
        except (AttributeError, tk.TclError):
            pass
        self._ds_last = None
        self.refresh_data_status()

    def _check_project_data(self, path, name):
        """After a project is opened: the program follows the project's data and says
        that it did.

        Asking on every opening was a needless step: the project owns its own
        choice, so the only sensible default answer was "compute on the project's
        data". We ask only when the choice cannot be met — because those files are
        no longer on the disk.
        """
        try:
            saved = projects.data_of(path)
        except OSError:
            return
        now = self._data_now()
        state = projects.data_state(saved, now)
        if state in ("none", "same"):
            return
        if state == "changed":
            self._covered(lambda: self._apply_project_data(saved))
            self._project_msg(L("Program przestawiony na dane projektu: "
                                + (saved.get("data_version") or saved.get("organism") or "—")
                                + ". Zmiana w „Danych projektu”.",
                                "The program was switched to the project\u2019s data: "
                                + (saved.get("data_version") or saved.get("organism") or "—")
                                + ". Change it in “Project data”."))
            self._pdata_fill()
            return
        dlg = ProjectDataDialog(self, name, saved, now, state,
                                projects.data_differences(saved, now))
        self.wait_window(dlg)
        if dlg.result == "data":
            self.show("data")
        elif dlg.result == "current":
            self._project_msg(L("Projekt policzy się na obecnych danych — zmiana zostanie "
                                "odnotowana w projekcie i w raporcie.",
                                "The project will be computed on the current data — the change "
                                "will be recorded in the project and in the report."), ok=False)

    def _project_use(self, path, name, created=False):
        """Sets the current project and unlocks the tools."""
        self.project_path, self.project_name = path, name
        self.cfg["project"] = name
        try:
            self.proj.set(name)                  # pole na stronie projektowania zgodne
        except (AttributeError, tk.TclError):
            pass
        self._project_refresh()
        self._paint_nav()
        self._project_msg(tr("Utworzono projekt " if created else "Otwarto projekt ") + name)
        hint = getattr(self, "_project_hint", "")
        if hint:
            self._project_hint = ""
            self.after(60, lambda: self.show(hint))
        if not created:                       # a new project does not have its own data yet
            self.after(120, lambda: self._check_project_data(path, name))

    def _project_open_dir(self, pr):
        self._project_use(pr["dir"], pr["name"])
        dirs = pr.get("mode_dirs") or {}
        for m in ("main", "pan"):
            if m in dirs:
                self.load_results(dirs[m])
                return

    def _project_refresh(self):
        """Reading the list of projects and redrawing it under the cover.

        The list is rebuilt from scratch, and that changes the layout of the page —
        under the rule "nothing is drawn in front of the user" this has to happen
        under the cover. Without it CustomTkinter can still draw an element that
        has just disappeared, and raises "invalid command name".
        """
        try:
            self.projects = projects.list_projects(self._projects_base())
        except OSError:
            self.projects = []
        try:
            self.project_pill.set(self.project_name if self.project_open() else "brak projektu",
                                  "ok" if self.project_open() else "bad")
        except (AttributeError, tk.TclError):
            pass
        if getattr(self, "_ui_ready", False):
            self._covered_ui(self._project_list_render, page="project")
        else:
            self._project_list_render()        # while the page is being built the cover is not needed

    def _project_list_render(self):
        """Redrawing the list — only when its content has really changed.

        Just as with the list of files on the "Data and databases" page:
        destroying and recreating the elements on every refresh costs, and on top
        of that a pending draw of a destroyed element ends in "invalid command
        name".
        """
        box = getattr(self, "project_list", None)
        if box is None or not box.winfo_exists():
            return
        sig = json.dumps([[p.get("dir"), p.get("name"), p.get("n_genes"), p.get("n_analyses"),
                           p.get("updated"), p.get("created"), p.get("modes")]
                          for p in self.projects] + [getattr(self, "project_path", "")],
                         sort_keys=True)
        # The signature is kept ON THE CARD, not on the window. Kept on the window
        # it outlived the card itself: after a rebuild (a language switch) the new,
        # empty card carried the old signature, the redraw was skipped as
        # unnecessary, and the list stayed empty although the projects were there -
        # which is what made an open project vanish from the screen while the pages
        # it unlocks stayed open.
        if sig == getattr(box, "_hf_list_sig", None):
            return
        box._hf_list_sig = sig
        # first the element disappears from the layout (that stops the <Configure> events,
        # which make CustomTkinter redraw the canvas), and only then is it destroyed
        kids = list(box.winfo_children())
        for w in kids:
            try:
                w.pack_forget()
            except tk.TclError:
                pass
        try:
            box.update_idletasks()
        except tk.TclError:
            pass
        for w in kids:
            try:
                w.destroy()
            except tk.TclError:
                pass
        if not self.projects:
            ctk.CTkLabel(box, text=tr("Nie ma jeszcze żadnego projektu — nazwij pierwszy "
                                      "po lewej stronie."),
                         font=_font(13), text_color=MUTED, anchor="w",
                         justify="left", wraplength=420).pack(fill="x", padx=10, pady=10)
            return
        for pr in self.projects:
            self._project_row(box, pr)

    def _project_row(self, box, pr):
        cur = pr["dir"] == getattr(self, "project_path", "")
        f = ctk.CTkFrame(box, fg_color=(BRAND if cur else CARD2), corner_radius=12,
                         border_width=1, border_color=(BRAND_LIGHT if cur else LINE))
        f.pack(fill="x", padx=6, pady=4)
        head = ctk.CTkFrame(f, fg_color="transparent")
        head.pack(fill="x", padx=14, pady=(10, 0))
        ctk.CTkLabel(head, text=pr["name"], font=_font(14, "bold"),
                     text_color=("#FFFFFF" if cur else INK), anchor="w").pack(side="left")
        if not cur:
            ghost_button(head, "Otwórz", lambda p=pr: self._project_open_dir(p),
                         width=90).pack(side="right")
        else:
            ctk.CTkLabel(head, text=tr("otwarty"), font=_font(11, "bold"),
                         text_color="#FFFFFF").pack(side="right")
        bits = []
        if pr.get("n_genes"):
            bits.append(f"{pr['n_genes']} " + tr("genów"))
        if pr.get("n_analyses"):
            bits.append(f"{pr['n_analyses']} " + tr("analiz"))
        if pr.get("modes"):
            bits.append(projects.mode_label(pr["modes"]))
        line = " · ".join(bits) or tr("pusty")
        ctk.CTkLabel(f, text=line, font=_font(11),
                     text_color=("#E4DBFF" if cur else MUTED), anchor="w").pack(
            fill="x", padx=14, pady=(2, 0))
        dates = tr("utworzony") + f" {pr.get('created', '—')}"
        if pr.get("updated") and pr["updated"] != pr.get("created"):
            dates += " · " + tr("zmieniony") + f" {pr['updated']}"
        ctk.CTkLabel(f, text=dates, font=_font(10),
                     text_color=("#CBBCF2" if cur else MUTED), anchor="w").pack(
            fill="x", padx=14, pady=(0, 10))

    # ══════════════════════════════════════════════════════════════════════════
    #  PROJECT DATA (a subordinate entry of "Project")
    # ══════════════════════════════════════════════════════════════════════════
    #: the data file fields shown on the "Project data" page
    PDATA_FILES = (("local_folder", "Folder danych organizmu", "folder"),
                   ("local_index", "Indeks sekwencji (plik .sqlite)", "file"),
                   ("blast_db", "Baza BLAST RNA (off-target)", "db"),
                   ("genome_db", "Baza genomowa (region DNA, SNP)", "db"))

    def _page_pdata(self, p):
        """The organism and the files THIS project computes on.

        Primer design needs the organism data more than any other tool
        (transcripts, exons, off-target), so the choice belongs to the project,
        not to the program — otherwise the same project would be computed once on
        mouse and once on human, depending on what happened to be set.
        Downloading organisms and building databases stays where it was: on the
        "Data and databases" page, because that is the library of the whole
        program, shared by the projects.
        """
        p.grid_columnconfigure(0, weight=3, uniform="pd")
        p.grid_columnconfigure(1, weight=2, uniform="pd")
        p.grid_rowconfigure(1, weight=1)
        hdr = ctk.CTkFrame(p, fg_color="transparent")
        hdr.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        ctk.CTkLabel(hdr, text="Dane projektu", font=_font(24, "bold"),
                     text_color=INK).pack(side="left")
        self.pd_proj = Pill(hdr, "brak projektu", "bad")
        self.pd_proj.pack(side="right")

        left = ctk.CTkScrollableFrame(p, fg_color="transparent")
        left.grid(row=1, column=0, sticky="nsew", padx=(0, 12))

        c = Card(left, "1. Organizm i wydanie",
                 "Do wyboru są organizmy pobrane na tym komputerze. Wydanie danych jest "
                 "częścią wyniku — projekt policzony na innym wydaniu nie jest wprost "
                 "porównywalny z poprzednim.")
        c.pack(fill="x", pady=(0, 12))
        self.pd_sp = scroll_dropdown(ctk.CTkOptionMenu(
            c, values=self._species_values(), height=34, font=_font(13), fg_color=CARD2,
            button_color=BRAND, button_hover_color=BRAND_H, text_color=INK,
            dynamic_resizing=False,
            command=lambda _v=None: self._covered_ui(self._pdata_sp_pick, page="pdata")))
        self.pd_sp.pack(fill="x", padx=18, pady=(12, 6))
        self.pd_org = scroll_dropdown(ctk.CTkOptionMenu(
            c, values=[tr(self.NO_DATA)], height=34, font=_font(13),
            fg_color=CARD2, button_color=BRAND, button_hover_color=BRAND_H, text_color=INK,
            dynamic_resizing=False,
            command=lambda _v=None: self._covered_ui(self._pdata_pick, page="pdata")))
        self.pd_org.pack(fill="x", padx=18, pady=(0, 6))
        self.pd_org_msg = fitwrap(ctk.CTkLabel(c, text="", font=_font(11), text_color=MUTED,
                                               anchor="w", justify="left", wraplength=420))
        self.pd_org_msg.pack(fill="x", padx=18, pady=(0, 8))
        row = ctk.CTkFrame(c, fg_color="transparent")
        row.pack(fill="x", padx=18, pady=(0, 16))
        self.pd_lib_btn = ghost_button(row, "Otwórz „Dane i bazy”",
                                       lambda: self.show("data"), width=180)
        self.pd_lib_btn.pack(side="left")
        fitwrap(ctk.CTkLabel(row, text=L("  nie ma tu organizmu albo wydania? tam się je "
                                         "pobiera do biblioteki programu",
                                         "  organism or release missing here? that is where "
                                         "you download it into the program library"),
                             font=_font(11), text_color=MUTED, anchor="w",
                             justify="left", wraplength=240)).pack(side="left", fill="x",
                                                                   expand=True)

        c = Card(left, "2. Pliki", "Program wypełnia je z profilu organizmu. Zmieniaj tylko "
                                   "wtedy, gdy trzymasz dane gdzie indziej.")
        c.pack(fill="x", pady=(0, 12))
        self.pd_entries, self.pd_labels, self.pd_btns = {}, {}, {}
        for key, label, kind in self.PDATA_FILES:
            lab = ctk.CTkLabel(c, text=label, font=_font(11), text_color=MUTED, anchor="w",
                               justify="left")
            lab.pack(fill="x", padx=18, pady=(10, 2))
            self.pd_labels[key] = lab
            r = ctk.CTkFrame(c, fg_color="transparent")
            r.pack(fill="x", padx=18, pady=(0, 2))
            e = ctk.CTkEntry(r, height=32, font=_font(11))
            e.pack(side="left", fill="x", expand=True)
            self.pd_entries[key] = e
            b = ghost_button(r, "Wskaż…", lambda k=key, kd=kind: self._pdata_pick_path(k, kd),
                             width=84)
            b.pack(side="left", padx=(8, 0))
            self.pd_btns[key] = b
        ctk.CTkFrame(c, fg_color="transparent", height=14, corner_radius=0).pack()

        right = ctk.CTkFrame(p, fg_color="transparent")
        right.grid(row=1, column=1, sticky="nsew")
        right.grid_columnconfigure(0, weight=1)
        right.grid_rowconfigure(1, weight=1)
        act = Card(right, "Dane tego projektu")
        act.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        self.pd_state = fitwrap(ctk.CTkLabel(act, text="", font=_font(12), text_color=MUTED,
                                             anchor="w", justify="left", wraplength=320))
        self.pd_state.pack(fill="x", padx=18, pady=(10, 6))
        self.pd_get = ghost_button(act, "Pobierz to wydanie", lambda: self.show("data"),
                                   width=180)
        self.pd_btn = primary_button(act, "Zastosuj do projektu", self._pdata_apply, height=40)
        self.pd_btn.pack(fill="x", padx=18, pady=(4, 6))
        self.pd_msg = fitwrap(ctk.CTkLabel(act, text="", font=_font(11), text_color=MUTED,
                                           anchor="w", justify="left", wraplength=320))
        self.pd_msg.pack(fill="x", padx=18, pady=(0, 14))
        info = Card(right, "Co to zmienia")
        info.grid(row=1, column=0, sticky="nsew")
        fitwrap(ctk.CTkLabel(
            info, text=L("Startery projektuje się na tych danych. Pozostałe narzędzia "
                         "(klonowanie, SNP) mają własny wybór w swojej karcie — gdy ich "
                         "zestaw jest powiązany z projektem, program uzupełnia go stąd.\n\n"
                         "Wydanie zapisuje się w projekcie i w raporcie, więc po roku widać, "
                         "na czym liczyłaś.",
                         "Primers are designed on this data. The other tools (cloning, SNP) "
                         "have their own choice in their card — when their set is linked to "
                         "a project, the program fills it in from here.\n\n"
                         "The release is recorded in the project and in the report, so a year "
                         "later it is clear what it was computed on."),
            font=_font(12), text_color=MUTED, anchor="w", justify="left",
            wraplength=320)).pack(fill="x", padx=18, pady=(12, 14))

    #: the "do not narrow to one organism" entry in the selection list
    ANY_SPECIES = "— dowolny organizm —"
    #: what to show when the program's library is empty
    NO_DATA = "— brak pobranych danych —"

    def _data_have(self, o):
        """Whether the data of this release are on the disk (even if incomplete)."""
        return self._version_state(o)[0] in ("complete", "partial")

    def _data_species(self):
        """The species for which anything has been downloaded: name -> species key."""
        out = {}
        for key, grp in self._species_groups().items():
            have = [o for o in grp if self._data_have(o)]
            if have:
                out[have[0].get("name", key)] = key
        return dict(sorted(out.items()))

    def _species_values(self):
        """The list of organisms to choose from: the same as in "Data and databases".

        First "My organisms" (the ones added by hand as well), then the built-in
        catalogue in groups. **Any** of them can be chosen — when nothing is
        downloaded for a given organism, the program says so plainly instead of
        pretending that there is no such organism.
        """
        return [tr(self.ANY_SPECIES)] + self._org_combo_values()

    def _species_pick(self, label):
        """A label from the list -> (the species key or "", the organism name or "").

        Returns an empty key when there are no data at all for that organism yet
        (or when a group header was clicked — that is not a choice).
        """
        label = (label or "").strip()
        if not label or label.startswith("──") or label == tr(self.ANY_SPECIES):
            return "", ""
        name = label.split(" — ")[0].strip()
        for key, grp in self._species_groups().items():
            if grp and grp[0].get("name", "").lower() == name.lower():
                return (key if any(self._data_have(o) for o in grp) else ""), name
        return "", name

    def _pdata_orgs(self, species=""):
        """The **downloaded** releases: label -> profile, optionally for one species
        only.

        We do not show the releases that are not on the disk — the choice is meant
        to cover what can really be computed with. What is missing is downloaded
        in "Data and databases". When the species is narrowed down, the label is
        the release itself (the name is beside it).
        """
        out = {}
        for key, grp in self._species_groups().items():
            if species and key != species:
                continue
            for o in self._sorted_versions(grp):
                if not self._data_have(o):
                    continue
                stan = self._version_state(o)[0]
                mark = " · " + tr("niepełne") if stan == "partial" else ""
                rel = organisms.data_release(o)
                out[(f"{rel}{mark}" if species
                     else f"{o.get('name', '')} · {rel}{mark}")] = o
        return out

    def _pdata_label(self, o, species=""):
        for lab, prof in self._pdata_orgs(species).items():
            if prof.get("slug") == o.get("slug"):
                return lab
        return ""

    def _pdata_fill(self):
        """Fills the page with what the project has saved (and when it has nothing —
        with what is set in the program)."""
        if not hasattr(self, "pd_org"):
            return
        open_ = self.project_open()
        self.pd_proj.set(self.project_name if open_ else "brak projektu",
                         "ok" if open_ else "bad")
        saved = projects.data_of(self.project_path) if open_ else {}
        prof = (saved.get("org") or {}) if saved else {}
        cur = prof if prof.get("name") else self._org()
        self._pdata_sp = next((n for n, k in self._data_species().items()
                               if k == organisms.species_key(cur)), "")
        self._pdata_lists(cur)
        for key, _lab, _kind in self.PDATA_FILES:
            val = (saved.get({"local_folder": "folder", "local_index": "index"}.get(key, key))
                   if saved else "") or self.cfg.get(key, "")
            self._set_entry(self.pd_entries[key], val)
        self._pdata_asset_state(cur)
        self._pdata_state(saved)
        self._pdata_pick(quiet=True)

    def _pdata_state(self, saved=None):
        """Wiersz „na czym stoi ten projekt” + czerwone „Pobierz to wydanie”."""
        if not hasattr(self, "pd_state"):
            return
        if not self.project_open():
            self.pd_state.configure(text=L("Żaden projekt nie jest otwarty — otwórz albo "
                                           "utwórz projekt na stronie „Projekt”.",
                                           "No project is open — open or create one on the "
                                           "“Project” page."), text_color=MUTED)
            self.pd_get.pack_forget()
            self.pd_btn.configure(state="disabled")
            return
        self.pd_btn.configure(state="normal")
        saved = projects.data_of(self.project_path) if saved is None else saved
        stan = projects.data_state(saved, self._data_now())
        if stan == "none":
            self.pd_state.configure(text=L("Ten projekt nie ma jeszcze zapisanych danych — "
                                           "wybierz organizm i kliknij „Zastosuj do projektu”.",
                                           "This project has no data recorded yet — choose an "
                                           "organism and click “Apply to the project”."),
                                    text_color=MUTED)
            self.pd_get.pack_forget()
            return
        opis = saved.get("data_version") or saved.get("organism") or "—"
        if stan == "missing":
            self.pd_state.configure(text=L(f"Projekt policzono na: {opis}\nTych danych nie ma "
                                           "już na dysku — pobierz to wydanie albo policz na "
                                           "obecnych (zmiana zostanie odnotowana).",
                                           f"The project was computed on: {opis}\nThat data is "
                                           "no longer on disk — download this release or "
                                           "compute on the current one (the change is "
                                           "recorded)."), text_color=BAD)
            self.pd_get.pack(fill="x", padx=18, pady=(0, 6))
            return
        self.pd_get.pack_forget()
        if stan == "changed":
            self.pd_state.configure(text=L(f"Projekt policzono na: {opis}\nProgram ma teraz "
                                           "ustawione co innego — „Zastosuj do projektu” "
                                           "zapisze nowy wybór.",
                                           f"The project was computed on: {opis}\nThe program "
                                           "is set to something else now — “Apply to the "
                                           "project” records the new choice."), text_color=WARN)
        else:
            self.pd_state.configure(text=L(f"Projekt liczy na: {opis}", f"The project computes "
                                           f"on: {opis}"), text_color=OK)

    def _pdata_sp_key(self):
        """The species chosen on the page ("" = all, or no data for it)."""
        try:
            return self._species_pick(self.pd_sp.get())[0]
        except (AttributeError, tk.TclError):
            return ""

    def _pdata_sp_name(self):
        try:
            return self._species_pick(self.pd_sp.get())[1]
        except (AttributeError, tk.TclError):
            return ""

    def _pdata_sp_pick(self):
        """An organism has been chosen — we take the releases from its downloaded
        ones."""
        try:                                 # a group header is not a choice
            if (self.pd_sp.get() or "").strip().startswith("──"):
                self.pd_sp.set(tr(self.ANY_SPECIES))
        except (AttributeError, tk.TclError):
            pass
        self._pdata_lists(None)
        self._pdata_pick()

    def _pdata_lists(self, want=None):
        """Fills both selection fields; with an empty library it says so plainly.

        We do not show the releases that are not on the disk — the choice is meant
        to cover what can really be computed with.
        """
        species = self._data_species()
        wanted = self._pdata_sp_name()
        try:                                  # the organism is always chosen from the catalogue
            self.pd_sp.configure(values=self._species_values(), state="normal")
            if want is not None:
                self.pd_sp.set(next((v for v in self._species_values()
                                     if v.split(" — ")[0].strip().lower()
                                     == (want.get("name", "") or "").lower()),
                                    tr(self.ANY_SPECIES)))
                wanted = self._pdata_sp_name()
        except tk.TclError:
            pass
        if not species or (wanted and not self._pdata_sp_key()):
            try:
                self.pd_org.configure(values=[tr(self.NO_DATA)], state="disabled")
                self.pd_org.set(tr(self.NO_DATA))
            except tk.TclError:
                pass
            self.pd_org_msg.configure(
                text=(L(f"Dla organizmu {wanted} nie ma jeszcze pobranych danych — pobierz "
                        "je w „Danych i bazach”.",
                        f"No data has been downloaded for {wanted} yet — download it in "
                        "“Data and databases”.") if wanted else self._data_missing_text()),
                text_color=BAD)
            self._alert_button(self.pd_lib_btn, True)
            return
        self._alert_button(self.pd_lib_btn, False)
        key = self._pdata_sp_key()
        orgs = self._pdata_orgs(key)
        values = list(orgs) or [tr(self.NO_DATA)]
        try:
            self.pd_org.configure(values=values, state="normal")
            lab = self._pdata_label(want, key) if want is not None else ""
            self.pd_org.set(lab or values[0])
        except tk.TclError:
            pass

    def _pdata_pick(self, quiet=False):
        """Wybrano organizm z listy: podpowiadamy jego pliki i stan pobrania."""
        if not hasattr(self, "pd_org"):
            return
        prof = self._pdata_orgs(self._pdata_sp_key()).get(self.pd_org.get())
        if prof is None:
            if not self._pdata_sp_name():      # opis dla wybranego organizmu
                self.pd_org_msg.configure(text=self._data_missing_text(), text_color=BAD)
            return                             # _pdata_lists has already written it
        stan, _size, folder = self._version_state(prof)
        txt = {"complete": L("Dane tego wydania są kompletne (indeks + baza RNA).",
                             "This release is complete (index + RNA database)."),
               "partial": L("Dane tego wydania są niepełne — uzupełnij je na stronie "
                            "„Dane i bazy”.",
                            "This release is incomplete — complete it on the “Data and "
                            "databases” page."),
               "none": L("Tego wydania nie ma na dysku — pobierz je na stronie „Dane i bazy”.",
                         "This release is not on disk — download it on the “Data and "
                         "databases” page.")}[stan]
        self.pd_org_msg.configure(text=txt, text_color=(MUTED if stan == "complete" else WARN))
        if quiet:
            return
        paths = (self.cfg.get("org_paths") or {}).get(self._org_key(prof)) or {}
        if self._org_key(prof) == self._org_key():
            paths = {k: self.cfg.get(k, "") for k in self.PATH_KEYS}
        guess = datasets.scan_folder(folder) if folder and os.path.isdir(folder) else {}
        # what is not on the disk, the program offers where it would build it itself
        plan = {"local_folder": folder,
                "local_index": guess.get("index") or (datasets.index_path(folder)
                                                      if folder else ""),
                "blast_db": guess.get("rna_db") or (datasets.blast_db_path(folder, prof)
                                                    if folder else ""),
                "genome_db": guess.get("genome_db") or (
                    datasets.blast_db_path(folder, prof, True)
                    if folder and organisms.has_genome(prof) else "")}
        for key, _lab, _kind in self.PDATA_FILES:
            self._set_entry(self.pd_entries[key], paths.get(key) or plan.get(key, ""))
        self._pdata_asset_state(prof)

    def _pdata_asset_state(self, prof):
        """The fields of the components this organism cannot have are inactive — with
        the reason next to the name, not an empty field with no explanation."""
        for key, label, _kind in self.PDATA_FILES:
            if key not in organisms.ASSETS:
                continue
            why = organisms.asset_reason(prof, key)
            try:
                self.pd_labels[key].configure(
                    text=tr(label) + (" — " + tr("niedostępna: ") + tr(why) if why else ""))
                self.pd_entries[key].configure(state="disabled" if why else "normal")
                self.pd_btns[key].configure(state="disabled" if why else "normal")
            except (AttributeError, KeyError, tk.TclError):
                pass

    def _pdata_pick_path(self, key, kind):
        if kind == "folder":
            fn = filedialog.askdirectory(parent=self, title=tr("Wskaż folder danych"))
        elif kind == "db":
            fn = filedialog.askopenfilename(
                parent=self, title=tr("Wskaż dowolny plik bazy BLAST (.nsq/.nin/.nal)"))
            if fn:
                fn = re.sub(r"(\.\d\d)?\.(n[a-z]{2})$", "", fn)
        else:
            fn = filedialog.askopenfilename(parent=self, title=tr("Wskaż plik indeksu"))
        if fn:
            self._set_entry(self.pd_entries[key], fn)

    def _pdata_apply(self):
        """Saves the choice in the project and switches the program to it.

        The project owns this choice — the program only follows it. The change is
        saved in project.json, so the report will say what it was computed on.
        """
        if not self.project_open():
            return
        prof = self._pdata_orgs(self._pdata_sp_key()).get(self.pd_org.get())
        if prof is None:
            self.pd_msg.configure(text=L("Najpierw pobierz organizm na stronie „Dane "
                                         "i bazy”.",
                                         "First download an organism on the “Data and "
                                         "databases” page."), text_color=BAD)
            return
        vals = {k: self.pd_entries[k].get().strip() for k, _l, _kd in self.PDATA_FILES}
        if not vals.get("local_index"):
            self.pd_msg.configure(text=L("Potrzebny jest indeks sekwencji — wskaż plik "
                                         "albo pobierz dane.",
                                         "A sequence index is needed — point to the "
                                         "file or download the data."), text_color=BAD)
            return
        self._covered(lambda: self._pdata_commit(prof, vals))

    def _pdata_commit(self, prof, vals):
        if self._org_key(prof) != self._org_key():
            self._set_organism(dict(prof))
        for k, v in vals.items():
            self.cfg[k] = v
        self.cfg.setdefault("org_paths", {})[self._org_key()] = \
            {k: self.cfg.get(k, "") for k in self.PATH_KEYS}
        save_settings(self.cfg)
        data = projects.data_binding(prof, dict(self.cfg),
                                     organisms.data_version(prof))
        try:
            projects.set_data(self.project_path, data)
        except OSError as e:
            self.pd_msg.configure(text=f"{tr('Nie udało się zapisać')}: {e}", text_color=BAD)
            return
        self._ds_last = None
        self.refresh_data_status()
        self._pdata_state(data)
        self.pd_msg.configure(text=L(f"Zapisano w projekcie „{self.project_name}”.",
                                     f"Recorded in project “{self.project_name}”."),
                              text_color=OK)
        for t in self.DATA_TOOLS:
            self._data_line_refresh(t)

    def _page_design(self, p):
        # uniform: the column proportions are fixed — long log lines do not push the right column apart
        p.grid_columnconfigure(0, weight=3, uniform="design")
        p.grid_columnconfigure(1, weight=2, uniform="design")
        p.grid_rowconfigure(1, weight=1)
        hdr = ctk.CTkFrame(p, fg_color="transparent")
        hdr.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        ctk.CTkLabel(hdr, text="Projektowanie starterów", font=_font(24, "bold"),
                     text_color=INK).pack(side="left")
        self.org_pill = Pill(hdr, self._org_label(), "info")
        self.org_pill.pack(side="right", padx=8)

        left = ctk.CTkScrollableFrame(p, fg_color="transparent")
        left.grid(row=1, column=0, sticky="nsew", padx=(0, 12))
        right = ctk.CTkFrame(p, fg_color="transparent")
        right.grid(row=1, column=1, sticky="nsew")
        right.grid_rowconfigure(1, weight=1)
        right.grid_columnconfigure(0, weight=1)

        # 1. the project (the list of projects stays across a window rebuild)
        self.projects = getattr(self, "projects", [])
        c = Card(left, "1. Projekt", "Nazwij nowy projekt albo wybierz istniejący, żeby dopisać "
                                     "do niego geny.")
        c.pack(fill="x", pady=(0, 12))
        row = ctk.CTkFrame(c, fg_color="transparent")
        row.pack(fill="x", padx=18, pady=(10, 4))
        self.proj = scroll_dropdown(ctk.CTkComboBox(
            row, values=[""], height=34, font=_font(13),
            command=lambda v: self._covered(lambda: self._project_selected(v)),
            button_color=BRAND, button_hover_color=BRAND_H))
        self.proj.set(self.cfg.get("project", ""))
        self.proj.pack(side="left", fill="x", expand=True)
        self.proj.bind("<KeyRelease>", lambda _e=None: self._project_info())
        self.proj_info = ctk.CTkLabel(c, text="", font=_font(12), text_color=MUTED,
                                      justify="left", anchor="w", wraplength=300)
        self.proj_info.pack(fill="x", padx=18, pady=(2, 2))
        fitwrap(self.proj_info)
        autowrap(self.proj_info, c)
        self.recompute = ctk.CTkCheckBox(c, text="Przelicz wszystkie geny projektu "
                                                 "(np. po zmianie ustawień)",
                                         fg_color=BRAND, hover_color=BRAND_H, text_color=INK,
                                         command=self._project_info)
        row = ctk.CTkFrame(c, fg_color="transparent")
        row.pack(fill="x", padx=18, pady=(6, 14), side="bottom")
        ctk.CTkLabel(row, text="Folder projektów:", font=_font(11), text_color=MUTED).pack(
            side="left")
        self.outdir = ctk.CTkEntry(row, height=30, font=_font(11))
        self.outdir.insert(0, self.cfg.get("outdir", DEFAULT_OUT))
        self.outdir.pack(side="left", fill="x", expand=True, padx=6)
        ghost_button(row, "…", self._pick_outdir, width=36, height=30).pack(side="left")

        # 2. geny
        c = Card(left, "2. Geny")
        c.pack(fill="x", pady=(0, 12))
        self.gene_input = PillSeg(c, values=list(self.GENE_INPUTS),
                                  command=lambda _v: self._gene_input_changed())
        self._gene_mode = self.cfg.get("gene_input", "refseq")
        self.gene_input.set(next(k for k, v in self.GENE_INPUTS.items() if v == self._gene_mode))
        self.gene_input.pack(anchor="w", padx=18, pady=(8, 2))
        self.genes_hint = fitwrap(ctk.CTkLabel(c, text="", font=_font(12), text_color=MUTED,
                                               anchor="w", justify="left", wraplength=300))
        self.genes_hint.pack(fill="x", padx=18, pady=(4, 0))
        self._gene_texts = {"refseq": self.cfg.get("genes") or "",
                            "fasta": self.cfg.get("fasta_text") or "",
                            "dna": self.cfg.get("dna_text") or ""}
        self.genes = ctk.CTkTextbox(c, height=140, font=_font(13, mono=True), corner_radius=10,
                                    border_width=1, border_color=LINE, fg_color=CARD2)
        self.genes.pack(fill="x", padx=18, pady=10)
        self.genes.insert("1.0", self._gene_texts[self._gene_mode])
        self.intronless = ctk.CTkCheckBox(
            c, text="Sekwencje bez intronów (bakterie, wirusy RNA, konstrukty cDNA)",
            fg_color=BRAND, hover_color=BRAND_H, text_color=INK)
        if self.cfg.get("intronless"):
            self.intronless.select()
        row = ctk.CTkFrame(c, fg_color="transparent")
        row.pack(fill="x", padx=18, pady=(0, 14))
        ghost_button(row, "Wczytaj z pliku…", self._load_genes, width=150).pack(side="left")
        ghost_button(row, "Przykład", self._example_genes, width=100).pack(side="left", padx=8)
        ghost_button(row, "Wyczyść", lambda: self._set_genes(""), width=90).pack(side="left")
        self._genes_row = row
        row.pack_configure(pady=(0, 6))
        row = ctk.CTkFrame(c, fg_color="transparent")
        row.pack(fill="x", padx=18, pady=(0, 14))
        self.refgenes_btn = ghost_button(row, "Geny referencyjne…", self._ref_genes, width=150)
        self.refgenes_btn.pack(side="left")
        self.gcount = ctk.CTkLabel(row, text="", text_color=MUTED, font=_font(12))
        self.gcount.pack(side="right")
        self.genes.bind("<KeyRelease>", lambda _e=None: self._count_genes())
        self._gene_input_changed(swap=False)

        # 2. wersja
        c = Card(left, "3. Strategia projektowania",
                 "Co ma mierzyć para starterów. Możesz zaznaczyć obie strategie — każda ma "
                 "w projekcie własne wyniki i raporty.")
        c.pack(fill="x", pady=(0, 12))
        start_modes = self.cfg.get("modes") or [self.cfg.get("mode", "main")]
        self.modes = {k: tk.BooleanVar(value=k in start_modes) for k in ("pan", "main")}
        grid = ctk.CTkFrame(c, fg_color="transparent")
        grid.pack(fill="x", padx=18, pady=(8, 14))
        grid.grid_columnconfigure((0, 1), weight=1, uniform="m")
        self.mode_cards = {}
        for i, (key, title, desc) in enumerate((
                ("pan", "Pan-izoformowa",
                 "Łączna ekspresja genu: jedna para daje produkt tej samej długości na KAŻDYM "
                 "kodującym wariancie. Ochrona gDNA: złącze wspólne → startery w różnych "
                 "egzonach."),
                ("main", "Wariant główny",
                 "Ekspresja jednego, głównego transkryptu (MANE Select): produkt TYLKO na nim. "
                 "Starter na złączu ekson–ekson obowiązkowo (≥ 12 nt 5′, 4–8 nt 3′)."))):
            card = ctk.CTkFrame(grid, fg_color=CARD2, corner_radius=12, border_width=2,
                                border_color=LINE)
            card.grid(row=0, column=i, sticky="nsew", padx=(0, 8) if i == 0 else (8, 0))
            rb = ctk.CTkCheckBox(card, text=title, variable=self.modes[key],
                                 font=_font(14, "bold"), text_color=INK, fg_color=BRAND,
                                 hover_color=BRAND_H, command=self._mode_changed)
            rb.pack(anchor="w", padx=14, pady=(12, 4))
            lb = ctk.CTkLabel(card, text=desc, font=_font(12), text_color=MUTED, justify="left",
                              wraplength=200, anchor="w")
            lb.pack(fill="x", padx=14, pady=(0, 12))
            fitwrap(lb)
            autowrap(lb, card, pad=30)
            for w in (card, lb):
                w.bind("<Button-1>", lambda _e=None, k=key: (
                    self.modes[k].set(not self.modes[k].get()), self._mode_changed()))
            self.mode_cards[key] = card
        self._mode_changed()

        # 3. warunki reakcji
        c = Card(left, "4. Warunki reakcji", "Wartości z karty mastermiksu — dimery i spinki "
                                             "liczone są w tych warunkach.")
        c.pack(fill="x", pady=(0, 12))
        g = ctk.CTkFrame(c, fg_color="transparent")
        g.pack(fill="x", padx=18, pady=(8, 14))
        lab = self.cfg.get("lab", {})
        self.lab = {}
        for i, (k, label, dv) in enumerate((("lab_mg", "Mg²⁺ [mM]", 3.0),
                                            ("lab_primer_nm", "Starter [nM]", 500.0),
                                            ("lab_dntp", "dNTP [mM]", 0.8),
                                            ("lab_mv", "K⁺/Na⁺ [mM]", 50.0),
                                            ("lab_ta", "Ta [°C]", 60.0))):
            f = ctk.CTkFrame(g, fg_color="transparent")
            f.grid(row=i // 3, column=i % 3, padx=(0, 14), pady=(0, 6), sticky="w")
            ctk.CTkLabel(f, text=label, font=_font(11), text_color=MUTED).pack(anchor="w")
            e = ctk.CTkEntry(f, width=120, height=32)
            e.insert(0, str(lab.get(k, dv)))
            e.pack()
            self.lab[k] = e

        # 4. parametry
        c = Card(left, "5. Parametry")
        c.pack(fill="x", pady=(0, 12))
        g = ctk.CTkFrame(c, fg_color="transparent")
        g.pack(fill="x", padx=18, pady=(8, 6))
        prm = self.cfg.get("params", {})
        ctk.CTkLabel(g, text="Profil", font=_font(11), text_color=MUTED).grid(row=0, column=0,
                                                                             sticky="w")
        self.profile = PillSeg(g, values=["restrykcyjny", "standard"])
        self.profile.set(prm.get("profile", "restrykcyjny"))
        self.profile.grid(row=1, column=0, columnspan=3, sticky="w", pady=(4, 12))
        ctk.CTkLabel(g, text="Materiał i odwrotna transkrypcja", font=_font(11),
                     text_color=MUTED).grid(row=4, column=0, columnspan=3, sticky="w",
                                            pady=(12, 0))
        self.material = PillSeg(g, values=list(self.MATERIALS),
                                command=self._material_changed)
        self.material.set(next((k for k, v in self.MATERIALS.items()
                                if v == prm.get("material", "standard")), "Standardowy"))
        self.material.grid(row=5, column=0, columnspan=3, sticky="w", pady=(4, 2))
        self.material_hint = fitwrap(ctk.CTkLabel(
            g, text="", font=_font(11), text_color=MUTED, anchor="w", justify="left",
            wraplength=300))
        self.material_hint.grid(row=6, column=0, columnspan=3, sticky="ew", pady=(2, 0))
        ctk.CTkLabel(g, text="Detekcja produktu", font=_font(11), text_color=MUTED).grid(
            row=7, column=0, columnspan=3, sticky="w", pady=(12, 0))
        self.detection = PillSeg(g, values=list(self.DETECTIONS),
                                 command=self._detection_changed)
        self.detection.set(next((k for k, v in self.DETECTIONS.items()
                                 if v == prm.get("detection", "qpcr")), "qPCR"))
        self.detection.grid(row=8, column=0, columnspan=3, sticky="w", pady=(4, 2))
        self.detection_hint = fitwrap(ctk.CTkLabel(
            g, text="", font=_font(11), text_color=MUTED, anchor="w", justify="left",
            wraplength=300))
        self.detection_hint.grid(row=9, column=0, columnspan=3, sticky="ew", pady=(2, 0))
        self.params = {}
        for i, (k, label, dv) in enumerate((("amplicon_min", "Amplikon min [bp]", 70),
                                            ("amplicon_max", "Amplikon max [bp]", 150),
                                            ("max_report", "Par w raporcie", 15))):
            ctk.CTkLabel(g, text=label, font=_font(11), text_color=MUTED).grid(row=2, column=i,
                                                                               sticky="w")
            e = ctk.CTkEntry(g, width=120, height=32)
            e.insert(0, str(prm.get(k, dv)))
            e.grid(row=3, column=i, sticky="w", padx=(0, 14))
            self.params[k] = e
        self._material_hint()
        g2 = ctk.CTkFrame(c, fg_color="transparent")
        g2.pack(fill="x", padx=18, pady=(4, 14))
        self.ignore_pred = ctk.CTkCheckBox(g2, text="Pomijaj warianty przewidywane (XM_/XR_)",
                                           fg_color=BRAND, hover_color=BRAND_H, text_color=INK)
        self.ignore_pred.pack(anchor="w", pady=2)
        self.require_spec = ctk.CTkCheckBox(g2, text="Pokazuj tylko pary spełniające "
                                                     "kryterium strategii",
                                            fg_color=BRAND, hover_color=BRAND_H, text_color=INK)
        self.require_spec.pack(anchor="w", pady=2)
        self.snp_box = ctk.CTkCheckBox(g2, text="Sprawdzaj SNP w miejscach wiązania",
                                       fg_color=BRAND, hover_color=BRAND_H, text_color=INK)
        self.snp_box.pack(anchor="w", pady=(2, 0))
        fitwrap(ctk.CTkLabel(g2, text="Ensembl / dbSNP — wymaga internetu", font=_font(11),
                             text_color=MUTED, anchor="w", justify="left",
                             wraplength=200)).pack(fill="x", padx=(30, 0), pady=(0, 2))
        self.probe_box = ctk.CTkCheckBox(g2, text="Zaprojektuj także sondę hydrolizującą "
                                                  "(TaqMan)",
                                         fg_color=BRAND, hover_color=BRAND_H, text_color=INK)
        self.probe_box.pack(anchor="w", pady=2)
        self.probe_box.configure(command=lambda: self._covered(self._probe_changed))
        self.probe_type = PillSeg(g2, values=list(self.PROBE_TYPES), font_size=12)
        self.probe_type.set(next((k for k, v in self.PROBE_TYPES.items()
                                  if v == prm.get("probe_type", "standard")), "Standardowa"))
        self.probe_type.pack(anchor="w", padx=(30, 0), pady=(4, 2))
        # the host: primers for a pathogen / a symbiont must not give a product in the host
        hr = ctk.CTkFrame(g2, fg_color="transparent")
        hr.pack(fill="x", pady=(10, 0))
        ctk.CTkLabel(hr, text="Kontrola gospodarza", font=_font(11), text_color=MUTED).pack(
            side="left")
        self.host_menu = ctk.CTkOptionMenu(hr, values=[tr("brak")], width=280, fg_color=CARD2,
                                           button_color=NAVY2, button_hover_color=BRAND_H,
                                           dropdown_fg_color=CARD2, text_color=INK,
                                           command=lambda _v: self._host_changed())
        scroll_dropdown(self.host_menu)
        self.host_menu.pack(side="left", padx=10)
        fitwrap(ctk.CTkLabel(g2, text="np. człowiek dla bakterii lub wirusa albo mysz przy "
                                      "ksenoprzeszczepie ludzkiego guza: para nie może dawać "
                                      "produktu na transkryptach (i genomie) gospodarza — dane "
                                      "gospodarza z „Moje organizmy”", font=_font(11),
                             text_color=MUTED, anchor="w", justify="left",
                             wraplength=200)).pack(fill="x", pady=(2, 2))
        self._refresh_host_menu()
        if prm.get("snp_check", True):
            self.snp_box.select()
        if prm.get("probe"):
            self.probe_box.select()
        self._probe_changed()
        if prm.get("ignore_predicted"):
            self.ignore_pred.select()
        if prm.get("require_spec"):
            self.require_spec.select()

        self.after(200, self.refresh_projects)

        # prawa kolumna: start + log
        act = Card(right)
        act.grid(row=0, column=0, sticky="ew")
        self.gate_label = ctk.CTkLabel(act, text="", font=_font(12), text_color=MUTED,
                                       justify="left", wraplength=300, anchor="w")
        self.gate_label.pack(fill="x", padx=18, pady=(16, 6))
        fitwrap(self.gate_label)
        self.run_btn = primary_button(act, "▶  Projektuj startery", self.start_design, height=46)
        self.run_btn.configure(font=_font(15, "bold"), state="disabled")
        self.run_btn.pack(fill="x", padx=18, pady=(4, 6))
        self.stop_btn = ghost_button(act, "Przerwij", self._cancel, state="disabled")
        self.stop_btn.pack(fill="x", padx=18, pady=(0, 8))
        # the progress bar: always in its place (the layout does not change), but
        # invisible (in the colour of the card) as long as no design is running (_show_progress)
        self.prog = ctk.CTkProgressBar(act, progress_color=CARD, fg_color=CARD, height=8)
        self.prog.set(0)
        self.prog.pack(fill="x", padx=18, pady=(4, 4))
        self.prog_label = ctk.CTkLabel(act, text="", font=_font(12), text_color=MUTED,
                                       anchor="w")
        self.prog_label.pack(fill="x", padx=18, pady=(0, 14))
        logc = Card(right, "Przebieg")
        logc.grid(row=1, column=0, sticky="nsew", pady=(12, 0))
        self.log = ctk.CTkTextbox(logc, font=_font(11, mono=True), fg_color=CARD2,
                                  corner_radius=10, wrap="none")
        readonly(self.log).pack(fill="both", expand=True, padx=12, pady=12)
        self._detection_hint()                 # the probe is not available with classic PCR

    GENE_INPUTS = {"Geny z bazy RefSeq": "refseq", "Własne sekwencje": "fasta",
                   "Region DNA": "dna"}
    GENE_HINTS = {
        "refseq": "Jeden gen w linii: Gene ID lub symbol, a po nim opcjonalnie: akcesja wariantu "
                  "(BRCA1 NM_007294), region docelowy (TP53 ex4-8 albo TP53 500-900) albo własne "
                  "startery do sprawdzenia: GEN FORWARD REVERSE [SONDA] — program ich nie "
                  "projektuje, tylko ocenia. W istniejącym projekcie: geny do dopisania lub "
                  "ponownego przeliczenia.",
        "fasta": "Wklej sekwencje transkryptów (organizm bez RefSeq, konstrukt, wirus) — "
                 "kolejne oddziel pustą linią. Nagłówek nie jest konieczny.\n"
                 "Kopiujesz z przeglądarki genomu? Zostaw egzony WIELKIMI literami, a introny "
                 "małymi — program wytnie introny i zapamięta granice egzonów (bez nich nie ma "
                 "ochrony przed gDNA). Można też wstawić „|” na granicy.\n"
                 "Warianty jednego genu: dopisz w nagłówku gene=SYMBOL (opcjonalnie main, "
                 "region=ex3-5). Kliknij „Przykład”, żeby zobaczyć gotowy wzór.",
        "dna": "Cel DNA (ChIP-qPCR, promotor, region genomu). Wklej współrzędne z przeglądarki "
               "genomu — chr1:1 000 000-1 000 400 NAZWA — albo kolumny: chr1 1000000 1000400 "
               "NAZWA. Numeracja od 1, oba końce włącznie, max 20 000 nt.\n"
               "Zamiast współrzędnych możesz wkleić samą sekwencję DNA (kolejne oddziel pustą "
               "linią).\n"
               "Specyficzność liczona na genomie wybranego organizmu — wymaga pobranego "
               "genomu.",
    }

    def _gene_mode_value(self):
        return self.GENE_INPUTS.get(self.gene_input.get(), "refseq")

    def _gene_input_changed(self, swap=True):
        """Switches the field between a list of genes and FASTA sequences (each mode
        has its own content)."""
        new = self._gene_mode_value()
        if swap and new != self._gene_mode:
            self._gene_texts[self._gene_mode] = self.genes.get("1.0", "end").rstrip("\n")
            self.genes.delete("1.0", "end")
            self.genes.insert("1.0", self._gene_texts.get(new, ""))
        self._gene_mode = new
        try:
            self.genes_hint.configure(text=self.GENE_HINTS[new])
            if new == "fasta":
                if not self.intronless.winfo_manager():
                    self.intronless.pack(anchor="w", padx=18, pady=(0, 6), before=self._genes_row)
            else:
                self.intronless.pack_forget()
        except (AttributeError, tk.TclError):
            pass
        self._count_genes()
        try:
            ready = getattr(self, "run_btn", None) is not None and \
                bool(self.gate_label.winfo_exists())
        except (AttributeError, tk.TclError):
            ready = False
        if ready:                       # w trakcie budowy strony przycisk jeszcze nie istnieje
            self._gate_ok(show=False)

    def _example_genes(self):
        if self._gene_mode_value() == "dna":
            import random
            rnd = random.Random(11)
            sq = "".join(rnd.choice("ACGT") for _ in range(420))
            self._set_genes(
                "; " + L("współrzędne z przeglądarki genomu, nazwa opcjonalna:",
                         "coordinates from a genome browser, name optional:") + "\n"
                "chr12:6,533,900-6,534,500 GAPDH_promotor\n"
                "chr1 11796000 11796400\n"
                "\n; " + L("albo sama sekwencja DNA (tu syntetyczna):",
                            "or just a DNA sequence (synthetic here):") + "\n"
                + "\n".join(sq[i:i + 70] for i in range(0, len(sq), 70)))
            return
        if self._gene_mode_value() != "fasta":
            self._set_genes("BIRC5\n259266\nBRCA1   NM_007294\nTP53   ex4-8")
            return
        import random
        rnd = random.Random(7)
        ex = ["".join(rnd.choice("ACGT") for _ in range(n)) for n in (160, 140, 120, 150, 300)]
        intr = ["gt" + "".join(rnd.choice("acgt") for _ in range(n)) + "ag" for n in (60, 80, 70, 90)]

        def wrap(sq):
            return "\n".join(sq[i:i + 70] for i in range(0, len(sq), 70))

        def gene(parts):
            """Exons in UPPERCASE, introns in lowercase — that is how the browser exports
            them."""
            out = []
            for i, e in enumerate(parts):
                out.append(e)
                if i < len(parts) - 1:
                    out.append(intr[i % len(intr)])
            return "".join(out)
        self._set_genes(
            "; " + L("przykład (sekwencje syntetyczne): egzony WIELKIMI literami,",
                     "example (synthetic sequences): exons in UPPERCASE,") + "\n"
            "; " + L("introny małymi — program sam wytnie introny.",
                     "introns in lowercase — the program removes the introns.") + "\n"
            "; " + L("gene=… łączy warianty genu, main = wariant główny.",
                     "gene=… groups variants, main = the main variant.") + "\n"
            ">wariant1 gene=PRZYKLAD main\n" + wrap(gene(ex)) + "\n"
            ">wariant2 gene=PRZYKLAD\n" + wrap(gene(ex[:2] + ex[3:])) + "\n")

    MATERIALS = {"Standardowy": "standard", "FFPE / zdegradowane RNA": "ffpe",
                 "RT z oligo(dT)": "oligodt"}
    MATERIAL_HINTS = {
        "standard": "Amplikon 70–150 bp w dowolnym miejscu transkryptu.",
        "ffpe": "Krótkie amplikony 60–100 bp — RNA z tkanek utrwalanych w formalinie lub "
                "częściowo zdegradowane (Antonov i in. 2005).",
        "oligodt": "Amplikon w ostatnich 1500 nt transkryptu (bliżej ogona poly(A)), gdy to "
                   "możliwe — wydajność RT z oligo(dT) maleje z odległością od końca 3′.",
    }

    DETECTIONS = {"qPCR": "qpcr", "PCR klasyczny (żel)": "gel", "dPCR": "dpcr"}
    DETECTION_HINTS = {
        "qpcr": "Pomiar w czasie rzeczywistym: krótkie amplikony, krzywa topnienia, opcjonalnie "
                "sonda.",
        "gel": "PCR klasyczny / RT-PCR z detekcją na żelu: dłuższe amplikony (domyślnie "
               "200–800 bp, max 3000 bp); bez krzywej topnienia, struktury amplikonu "
               "i dostępności matrycy; bez sondy.",
        "dpcr": "Cyfrowy PCR: krótkie amplikony (domyślnie 70–150 bp, max 200 bp), odczyt "
                "końcowy — bez krzywej topnienia. Stężenie i trawienie DNA genomowego "
                "policzysz na stronie „dPCR”.",
    }

    def _detection_value(self):
        try:
            return self.DETECTIONS.get(self.detection.get(), "qpcr")
        except AttributeError:
            return "qpcr"

    def _set_detection(self, value):
        key = next((k for k, v in self.DETECTIONS.items() if v == (value or "qpcr")), None)
        if key:
            self.detection.set(key)
        self._detection_hint()

    def _detection_hint(self):
        try:
            self.detection_hint.configure(text=self.DETECTION_HINTS[self._detection_value()])
            gel = self._detection_value() == "gel"
            if gel:
                self.probe_box.deselect()
                self._probe_changed()
            self.probe_box.configure(state="disabled" if gel else "normal")
        except (AttributeError, tk.TclError):
            pass

    def _detection_changed(self, _v=None):
        """Classic PCR sets longer amplicons; back again — the default 70-150 bp
        (only when the fields hold the values of the previous mode)."""
        cur = (self.params["amplicon_min"].get().strip(),
               self.params["amplicon_max"].get().strip())
        new = None
        if self._detection_value() == "gel" and cur in (("70", "150"), ("60", "100")):
            new = ("200", "800")
        elif self._detection_value() in ("qpcr", "dpcr") and cur == ("200", "800"):
            new = ("70", "150")
        if new:
            for k, v in zip(("amplicon_min", "amplicon_max"), new):
                self.params[k].delete(0, "end")
                self.params[k].insert(0, v)
        self._detection_hint()

    PROBE_TYPES = {"Standardowa": "standard",
                   "Podwójnie wygaszana": "dq"}

    def _probe_type_value(self):
        return self.PROBE_TYPES.get(self.probe_type.get(), "standard")

    def _probe_changed(self):
        """The kind of probe is visible only when the probe is ticked."""
        try:
            if self.probe_box.get():
                if not self.probe_type.winfo_manager():
                    self.probe_type.pack(anchor="w", padx=(30, 0), pady=(4, 2),
                                         after=self.probe_box)
            else:
                self.probe_type.pack_forget()
        except (AttributeError, tk.TclError):
            pass

    def _set_probe_type(self, value):
        key = next((k for k, v in self.PROBE_TYPES.items() if v == value), None)
        if key:
            self.probe_type.set(key)

    def _set_material(self, value):
        if value:
            key = next((k for k, v in self.MATERIALS.items() if v == value), None)
            if key:
                self.material.set(key)
                self._material_hint()

    def _material_value(self):
        return self.MATERIALS.get(self.material.get(), "standard")

    def _material_hint(self):
        try:
            self.material_hint.configure(text=self.MATERIAL_HINTS[self._material_value()])
        except (AttributeError, tk.TclError):
            pass

    def _material_changed(self, _v=None):
        """FFPE sets short amplicons; back again restores the default 70-150 bp (only
        when the fields hold the values of the previous material)."""
        mat = self._material_value()
        cur = (self.params["amplicon_min"].get().strip(), self.params["amplicon_max"].get().strip())
        new = None
        if mat == "ffpe":
            new = ("60", "100")
        elif cur == ("60", "100"):
            new = ("70", "150")
        if new:
            for k, v in zip(("amplicon_min", "amplicon_max"), new):
                self.params[k].delete(0, "end")
                self.params[k].insert(0, v)
        self._material_hint()

    def _set_genes(self, txt):
        self.genes.delete("1.0", "end")
        self.genes.insert("1.0", txt)
        self._count_genes()

    def _count_genes(self):
        err = None
        try:
            from gyracore_primer.engine import design as eng
            if self._gene_mode_value() == "dna":
                from gyracore_primer.assays import dna
                qs = dna.dna_queries(self.genes.get("1.0", "end"))
                n_loc = sum(1 for q in qs if "locus" in q[2])
                n_seq = len(qs) - n_loc
                det = ", ".join(
                    x for x in (L(f"{n_loc} ze współrzędnych", f"{n_loc} from coordinates")
                                if n_loc else "",
                                L(f"{n_seq} z sekwencji", f"{n_seq} from sequences")
                                if n_seq else "") if x)
                self.gcount.configure(
                    text=L(f"{len(qs)} region(ów) DNA", f"{len(qs)} DNA region(s)")
                    + (f" · {det}" if det and len(qs) else ""), text_color=MUTED)
                return
            if self._gene_mode_value() == "fasta":
                qs = eng.fasta_queries(self.genes.get("1.0", "end"))
                recs = [r for q in qs for r in q[2]["fasta"]]
                nseq = len(recs)
                njun = sum(len(r.get("junctions") or []) for r in recs)
                from_case = sum(r.get("case_junctions") or 0 for r in recs)
                det = L(f"{njun} złącz(y)", f"{njun} junction(s)") if njun else \
                    L("bez złączy — brak ochrony przed gDNA", "no junctions — no gDNA protection")
                if from_case:
                    det += L(" (z wielkości liter)", " (from letter case)")
                self.gcount.configure(
                    text=L(f"{len(qs)} gen(ów) · {nseq} sekwencji · {det}",
                           f"{len(qs)} gene(s) · {nseq} sequence(s) · {det}"),
                    text_color=MUTED if njun else WARN)
                return
            qs = eng.parse_genes_text(self.genes.get("1.0", "end"))
            n = len(qs)
            nchk = sum(len(q[2].get("check") or []) for q in qs)
        except ValueError as e:
            n, nchk, err = 0, 0, str(e)
        except Exception:                                    # noqa: BLE001
            n, nchk = 0, 0
        if err:
            self.gcount.configure(text=tr(err)[:70], text_color=BAD)
            return
        self.gcount.configure(text=f"{n} gen(ów)" + (L(f" · {nchk} par(y) do sprawdzenia",
                                                       f" · {nchk} pair(s) to check")
                                                     if nchk else ""), text_color=MUTED)

    def _mode_changed(self):
        for k, card in self.mode_cards.items():
            card.configure(border_color=BRAND if self.modes[k].get() else LINE)

    def selected_modes(self):
        return [m for m in ("main", "pan") if self.modes[m].get()]

    def _load_genes(self):
        if self._gene_mode_value() in ("fasta", "dna"):
            fn = filedialog.askopenfilename(
                title="Plik FASTA", filetypes=[("FASTA", "*.fa *.fasta *.fna *.ffn *.txt"),
                                               ("Wszystkie", "*")])
        else:
            fn = filedialog.askopenfilename(title="Plik z genami",
                                            filetypes=[("Tekst", "*.txt *.tsv *.csv"),
                                                       ("Wszystkie", "*")])
        if fn:
            with open(fn, encoding="utf-8", errors="replace") as fh:
                self._set_genes(fh.read())

    def _ref_genes(self):
        """Reference gene candidates from the literature -> added to the list of
        genes."""
        from gyracore_primer.assays import refgenes
        if self._gene_mode_value() == "fasta":
            messagebox.showinfo(APP_NAME, "Geny referencyjne dopisuje się do listy genów z bazy "
                                          "— przełącz pole na „Geny z bazy RefSeq”.")
            return
        org = self._org()
        panel = refgenes.panel_for(org)
        if not panel:
            messagebox.showinfo(APP_NAME, L(
                f"Brak listy kandydatów dla organizmu {org.get('name')}. Program ma listy z "
                "literatury dla: człowieka, myszy, szczura, drożdży (S. cerevisiae), "
                "rzodkiewnika (A. thaliana) i danio pręgowanego. Dla innych organizmów wybierz "
                "kandydatów z prac walidacyjnych dla swojego gatunku i tkanki, a ich stabilność "
                "sprawdź (geNorm, NormFinder).",
                f"No candidate list for {org.get('name')}. The program has literature lists "
                "for: human, mouse, rat, yeast (S. cerevisiae), Arabidopsis (A. thaliana) and "
                "zebrafish. For other organisms choose candidates from validation studies for "
                "your species and tissue, and check their stability (geNorm, NormFinder)."))
            return
        text = self.genes.get("1.0", "end")
        have = []
        for line in text.splitlines():
            s = line.split("#", 1)[0].strip().replace(",", " ").replace(";", " ")
            if s:
                have.append(s.split()[0])
        dlg = RefGenesDialog(self, org, panel, have)
        self.wait_window(dlg)
        if not dlg.result:
            return
        new, n = refgenes.add_to_text(text.rstrip("\n"), dlg.result)
        if n:
            self._set_genes(new)
            self.genes.see("end")

    def _pick_outdir(self):
        d = filedialog.askdirectory(title="Folder projektów")
        if d:
            self.outdir.delete(0, "end")
            self.outdir.insert(0, d)
            self.cfg["outdir"] = d
            save_settings(self.cfg)
            self.refresh_projects()

    # ── projekty ─────────────────────────────────────────────────────────────
    def _projects_base(self):
        # the Project page is built before the Design page, so the "Projects folder"
        # field
        # may not exist yet — then we take the value from the settings
        for w in ("outdir", "project_base"):
            try:
                v = getattr(self, w).get().strip()
                if v:
                    return v
            except (AttributeError, tk.TclError):
                continue
        return (self.cfg.get("outdir") or "").strip() or DEFAULT_OUT

    def refresh_projects(self):
        try:
            self.projects = projects.list_projects(self._projects_base())
        except Exception:                                    # noqa: BLE001
            self.projects = []
        self._drop_missing_saved_project()
        names = [p["name"] for p in self.projects]
        cur = self.proj.get()
        self.proj.configure(values=names or [""])
        self.proj.set(cur)
        if hasattr(self, "res_proj"):
            labels = self._project_labels()
            self.res_proj.configure(values=labels or ["— brak projektów —"])
            if not self.results:
                self.res_proj.set("wybierz projekt…" if labels else "— brak projektów —")
            else:
                root = getattr(self, "_res_root", "")
                for pr in self.projects:
                    if root and os.path.normpath(pr["dir"]) == os.path.normpath(root):
                        self.res_proj.set(pr["name"])
        self._project_info()

    def _project_labels(self):
        return [p["name"] for p in self.projects]

    def _find_project(self, name):
        name = (name or "").strip()
        if not name:
            return None
        for p in self.projects:
            if p["name"].lower() == name.lower() or \
                    os.path.basename(p["dir"]).lower() == projects.safe_name(name).lower():
                return p
        return None

    def _project_info(self):
        name = self.proj.get().strip()
        p = self._find_project(name)
        if not name:
            self.proj_info.configure(text="Wpisz nazwę nowego projektu albo wybierz istniejący "
                                          "z listy.", text_color=WARN)
            self.recompute.pack_forget()
            self.run_btn.configure(text="▶  Projektuj startery")
            return
        if p is None:
            if not projects.safe_name(name):
                self.proj_info.configure(
                    text="Tej nazwy nie da się zapisać jako folder — dodaj literę lub cyfrę.",
                    text_color=WARN)
                self.recompute.pack_forget()
                self.run_btn.configure(text="▶  Projektuj startery")
                return
            self.proj_info.configure(
                text=f"Nowy projekt — folder: {projects.project_dir(self._projects_base(), name)}",
                text_color=MUTED)
            self.recompute.pack_forget()
            self.run_btn.configure(text="▶  Projektuj startery")
            return
        genes = ", ".join(p["genes"][:12]) + (" …" if len(p["genes"]) > 12 else "")
        mode = projects.mode_label(p.get("modes"))
        self.proj_info.configure(
            text=f"Istniejący projekt · {p['n_genes']} gen(ów): {genes or '—'}\n"
                 f"Strategia: {mode} · utworzono: {p.get('created') or '—'} · "
                 f"ostatnia modyfikacja: {p['updated']}"
                 + (f" · program {p['version']}" if p.get("version") else ""),
            text_color=INK)
        self.recompute.pack(anchor="w", padx=18, pady=(4, 0))
        self.run_btn.configure(text="▶  Aktualizuj projekt" if not self.recompute.get()
                               else "▶  Przelicz cały projekt")

    def _project_selected(self, name):
        p = self._find_project(name)
        if p is None:
            self._project_info()
            return
        st = p.get("settings") or {}
        if p.get("modes"):
            for m in ("pan", "main"):
                self.modes[m].set(m in p["modes"])
            self._mode_changed()
        if st.get("profile"):
            self.profile.set(st["profile"])
        self._set_material(st.get("material") or "standard")
        self._set_detection(st.get("detection") or "qpcr")
        self._set_probe_type(st.get("probe_type") or "standard")
        for k, e in self.lab.items():
            if st.get(k) is not None:
                e.delete(0, "end")
                e.insert(0, str(st[k]))
        for k in ("amplicon_min", "amplicon_max"):
            if st.get(k) is not None:
                self.params[k].delete(0, "end")
                self.params[k].insert(0, str(st[k]))
        for key, box in (("ignore_predicted", self.ignore_pred),
                         ("require_main_specific", self.require_spec),
                         ("snp_check", self.snp_box), ("probe", self.probe_box)):
            if st.get(key) is not None:
                box.select() if st[key] else box.deselect()
        self._probe_changed()
        self._set_genes("")
        self.recompute.deselect()
        self._project_info()

    def _host_options(self):
        """{label: profile} — the data versions with a complete set of data (without
        the chosen one)."""
        out = {}
        cur = self._org_key()
        for o in self._my_orgs():
            if self._org_key(o) == cur:
                continue
            if self._version_state(o)[0] != "complete":
                continue
            out[f"{o['name']} ({tr(organisms.version_label(o))})"] = o
        return out

    def _refresh_host_menu(self):
        if getattr(self, "host_menu", None) is None:
            return
        opts = self._host_options()
        none = tr("brak")
        vals = [none] + sorted(opts)
        self.host_menu.configure(values=vals)
        want = (self.cfg.get("params") or {}).get("host_slug", "")
        lab = next((k for k, o in opts.items() if self._org_key(o) == want), none)
        self.host_menu.set(lab)

    def _host_changed(self):
        opts = self._host_options()
        o = opts.get(self.host_menu.get())
        self.cfg.setdefault("params", {})["host_slug"] = self._org_key(o) if o else ""
        save_settings(self.cfg)

    def _host_dbs(self):
        """(name, RNA database, genomic database) of the host, or (None, None, None)."""
        o = self._host_options().get(self.host_menu.get()) if getattr(
            self, "host_menu", None) is not None else None
        if not o:
            return None, None, None
        f = datasets.scan_folder(self._version_folder(o))
        if not f.get("rna_db"):
            raise ValueError(L(f"Gospodarz {o['name']}: brak bazy BLAST RNA — uzupełnij dane "
                               "w „Zarządzaj organizmami”.",
                               f"Host {o['name']}: no RNA BLAST database — complete the data in "
                               "“Manage organisms”."))
        return (f"{o['name']} ({organisms.version_label(o)})", f["rna_db"],
                f.get("genome_db") or None)

    def _collect_design(self):
        from gyracore_primer.engine import design as eng
        fasta_mode = self._gene_mode_value() == "fasta"
        dna_mode = self._gene_mode_value() == "dna"
        if dna_mode:
            from gyracore_primer.assays import dna
            try:
                queries = dna.dna_queries(self.genes.get("1.0", "end"))
            except ValueError as e:
                raise ValueError(L("Region DNA: ", "DNA region: ") + tr(str(e)))
        elif fasta_mode:
            try:
                queries = eng.fasta_queries(self.genes.get("1.0", "end"),
                                            intronless=bool(self.intronless.get()))
            except ValueError as e:
                raise ValueError(L("Sekwencje FASTA: ", "FASTA sequences: ") + tr(str(e)))
        else:
            queries = eng.parse_genes_text(self.genes.get("1.0", "end"))
        try:
            lab = {k: float(e.get().replace(",", ".")) for k, e in self.lab.items()}
            amin = int(self.params["amplicon_min"].get())
            amax = int(self.params["amplicon_max"].get())
            nrep = int(self.params["max_report"].get())
        except ValueError:
            raise ValueError("Warunki reakcji i parametry muszą być liczbami.")
        if not (0 < lab["lab_mg"] < 20 and 10 <= lab["lab_primer_nm"] <= 5000
                and 0 <= lab["lab_dntp"] < 10 and 40 <= lab["lab_ta"] <= 75):
            raise ValueError("Sprawdź warunki reakcji (Mg²⁺ 0–20 mM, starter 10–5000 nM, "
                             "Ta 40–75 °C).")
        amax_lim = {"gel": 3000, "dpcr": 200}.get(self._detection_value(), 1000)
        if not (50 <= amin < amax <= amax_lim):
            raise ValueError(f"Amplikon: min ≥ 50, min < max, max ≤ {amax_lim} bp.")
        modes = self.selected_modes()
        if dna_mode:
            modes = ["main"]                  # strategia nie dotyczy celu DNA
        if not modes:
            raise ValueError("Zaznacz co najmniej jedną strategię (pole „3. Strategia "
                             "projektowania”).")
        mode = modes[0]
        base = self._projects_base()
        name = self.proj.get().strip()
        if not name or not projects.safe_name(name):
            raise ValueError("Podaj nazwę projektu (pole „1. Projekt”).")
        outdir = projects.project_dir(base, name)
        host_name, host_rna, host_gen = self._host_dbs()
        over = dict(
            mode=mode, profile=self.profile.get(), outdir=outdir,
            blast_db=self.cfg.get("blast_db") or None,
            blast_genome_db=self.cfg.get("genome_db") or None, no_blast=False,
            blast_threads=max(1, (os.cpu_count() or 2) - 1),
            ignore_predicted=bool(self.ignore_pred.get()),
            require_main_specific=bool(self.require_spec.get()),
            snp_check=bool(self.snp_box.get()), probe=bool(self.probe_box.get()),
            material=self._material_value(), probe_type=self._probe_type_value(),
            detection=self._detection_value(),
            amplicon_min=amin, amplicon_max=amax, max_report=nrep,
            local_db=self.cfg.get("local_index") or None,
            organism=self._org()["name"], taxid=int(self._org().get("taxid") or 9606),
            data_org=self._org(),
            intronless=bool(self._org().get("intronless")),
            host_name=host_name or "", host_blast_db=host_rna, host_genome_db=host_gen,
            data_version=organisms.data_version(self._org()),
            lang=i18n.LANG, **lab)
        settings = projects.settings_of(dict(over, source="local"))
        proj = self._find_project(name)
        if proj:
            p_org = (proj.get("settings") or {}).get("organism") or "Homo sapiens"
            if p_org != over["organism"]:
                raise ValueError(L(
                    f"Projekt „{name}” dotyczy organizmu {p_org}, a wybrany jest "
                    f"{over['organism']}. Zmień organizm na stronie „Dane i bazy” albo nazwij "
                    "nowy projekt.",
                    f"Project “{name}” is for {p_org}, but {over['organism']} is selected. "
                    "Change the organism on the “Data & databases” page or name a new "
                    "project."))
        recompute = bool(self.recompute.get()) if proj else False
        if proj:
            diff = projects.differences(proj, settings)
            if diff and not recompute:
                if not messagebox.askyesno(
                        APP_NAME, "Ustawienia różnią się od ustawień projektu „" + proj["name"]
                        + "”:\n\n• " + "\n• ".join(diff)
                        + "\n\nWszystkie geny w projekcie muszą być policzone tak samo. "
                          "Przeliczyć cały projekt z nowymi ustawieniami?"):
                    raise ValueError("Anulowano. Przywróć ustawienia projektu (wybierz go "
                                     "ponownie z listy) albo zaznacz „Przelicz wszystkie geny”.")
                recompute = True
        old = []
        if proj:
            old = [tuple(q) for q in proj.get("queries") or []] or \
                  [(g, None) for g in proj["genes"]]
        have = {q[0].upper() for q in queries}
        full = [q for q in old if q[0].upper() not in have] + list(queries)
        plan = []
        for m in modes:
            # a new version in an existing project -> all the genes of the project
            new_mode = bool(proj) and m not in (proj.get("modes") or [])
            qm = full if (recompute or new_mode) else list(queries)
            if qm:
                d = projects.target_dir(outdir, m) if proj else \
                    os.path.join(outdir, projects.MODE_DIRS[m])
                plan.append({"mode": m, "queries": qm, "outdir": d,
                             "over": dict(over, mode=m, outdir=d)})
        if not plan:
            raise ValueError("Wpisz co najmniej jeden gen" + (" do dopisania (albo zaznacz "
                             "„Przelicz wszystkie geny projektu”)." if proj else "."))
        self._run_ctx = {"name": name, "dir": outdir, "settings": settings,
                         "queries": full if (recompute or not proj) else list(queries),
                         "modes": modes,
                         # the data this run was computed on — so that the project can
                         # later be repeated on the same release, and not "on anything at all"
                         "data": projects.data_binding(
                             self._org(), dict(self.cfg),
                             over.get("data_version", ""))}
        self._gene_texts[self._gene_mode] = self.genes.get("1.0", "end").strip()
        self.cfg.update({"genes": self._gene_texts["refseq"],
                         "fasta_text": self._gene_texts["fasta"][:500000],
                         "dna_text": self._gene_texts.get("dna", "")[:500000],
                         "gene_input": self._gene_mode,
                         "intronless": bool(self.intronless.get()), "mode": mode,
                         "modes": modes,
                         "lab": lab, "outdir": base, "project": name,
                         "params": {"profile": self.profile.get(), "amplicon_min": amin,
                                    "amplicon_max": amax, "max_report": nrep,
                                    "ignore_predicted": bool(self.ignore_pred.get()),
                                    "require_spec": bool(self.require_spec.get()),
                                    "snp_check": bool(self.snp_box.get()),
                                    "probe": bool(self.probe_box.get()),
                                    "material": self._material_value(),
                                    "detection": self._detection_value(),
                                    "probe_type": self._probe_type_value()}})
        save_settings(self.cfg)
        return plan

    def start_design(self):
        if self.busy:
            messagebox.showinfo(APP_NAME, f"Trwa: {self.busy}")
            return
        if not self._gate_ok(show=True):
            return
        try:
            plan = self._collect_design()
        except ValueError as e:
            messagebox.showerror(APP_NAME, str(e))
            return
        from gyracore_primer.engine import design as eng
        self.cancel_event.clear()
        gc.collect()                       # the Tk garbage is cleaned up in the window thread, not in the worker one
        self.busy = "projektowanie"
        self.log.delete("1.0", "end")
        self.prog.set(0)
        self._show_progress(True)
        total = sum(len(x["queries"]) for x in plan)
        self.prog_label.configure(
            text=f"Start: {total} obliczeń · " + " + ".join(eng.MODE_LABELS[x["mode"]].split(" —")[0]
                                                          for x in plan)
                 + f" · obliczenia: {self.bridge.label}")
        self.run_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self.results_dir = plan[0]["outdir"]
        self.results = []

        def work():
            done = 0
            try:
                for step in plan:
                    if self.cancel_event.is_set():
                        break
                    self.q.put(("log", "═" * 20 + f" {eng.MODE_LABELS[step['mode']]} "
                                + "═" * 20))
                    off = done
                    self.bridge.design(
                        step["queries"], step["over"],
                        on_log=lambda line: self.q.put(("log", line)),
                        on_gene=lambda sym, i, n, off=off: self.q.put(
                            ("gene_done", (sym, off + i, total))),
                        cancel_event=self.cancel_event)
                    done += len(step["queries"])
                self.q.put(("design_done", plan[0]["outdir"]))
            except Exception as e:                           # noqa: BLE001
                self.q.put(("design_error", f"{type(e).__name__}: {e}"))

        threading.Thread(target=work, daemon=True).start()

    def _cancel(self):
        self.cancel_event.set()
        self.prog_label.configure(text="Przerywam po bieżącym kroku…")

    # ══════════════════════════════════════════════════════════════════════════
    #  PAGE: RESULTS AND PREVIEW
    # ══════════════════════════════════════════════════════════════════════════
    def _page_results(self, p):
        p.grid_columnconfigure(1, weight=1)
        p.grid_rowconfigure(1, weight=1)
        hdr = ctk.CTkFrame(p, fg_color="transparent")
        hdr.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        # row 1: the title + the project selection (the names alone)
        top = ctk.CTkFrame(hdr, fg_color="transparent")
        top.pack(fill="x")
        ctk.CTkLabel(top, text="Wyniki i podgląd", font=_font(24, "bold"),
                     text_color=INK).pack(side="left")
        ghost_button(top, "Otwórz z dysku…", self.open_results_dialog,
                     width=140).pack(side="right")
        ghost_button(top, "Wczytaj analizę ⤒", self._proj_open_file,
                     width=150).pack(side="right", padx=(0, 8))
        self.res_proj = ctk.CTkOptionMenu(top, values=[tr("— brak projektów —")], width=320,
                                          height=36, font=_font(14, "bold"), fg_color=CARD2,
                                          button_color=BRAND, button_hover_color=BRAND_H,
                                          text_color=INK, command=lambda v: self._covered(
                                              lambda: self._open_project_label(v)),
                                          dynamic_resizing=False)
        scroll_dropdown(self.res_proj)
        self.res_proj.pack(side="right", padx=10)
        ctk.CTkLabel(top, text="Projekt", font=_font(12), text_color=MUTED).pack(side="right")
        # karta projektu
        self.proj_card = ctk.CTkFrame(hdr, fg_color=CARD, corner_radius=16, border_width=1,
                                      border_color=LINE)
        self.proj_card.pack(fill="x", pady=(12, 0))
        self.res_title = ctk.CTkLabel(self.proj_card, text="Brak wczytanych wyników — wybierz "
                                      "projekt z listy powyżej.", font=_font(13),
                                      text_color=MUTED, anchor="w")
        self.res_title.pack(fill="x", padx=18, pady=16)
        self.res_mode = None

        # the list of genes
        lc = Card(p, "Geny")
        lc.grid(row=1, column=0, sticky="nsw", padx=(0, 12))
        self.gene_list = ctk.CTkScrollableFrame(lc, fg_color="transparent", width=250)
        self.gene_list.pack(fill="both", expand=True, padx=8, pady=8)

        # the details
        self.detail = ctk.CTkScrollableFrame(p, fg_color="transparent")
        self.detail.grid(row=1, column=1, sticky="nsew")
        self._empty_detail()

    def _empty_detail(self, text=None):
        for w in self.detail.winfo_children():
            w.destroy()
        c = Card(self.detail)
        c.pack(fill="x")
        ctk.CTkLabel(c, text="", image=self._img("primer_design_icon_128.png", 72)).pack(
            pady=(30, 8))
        ctk.CTkLabel(c, text=text or "Uruchom projektowanie albo otwórz zapisane wyniki "
                                     "(folder z raportem index.html).",
                     font=_font(13), text_color=MUTED).pack(pady=(0, 30))

    # ══════════════════════════════════════════════════════════════════════════
    #  PROJECT PREVIEW: THE TOOL ICONS AND THEIR ANALYSES IN THE RESULTS WINDOW
    # ══════════════════════════════════════════════════════════════════════════
    #: the order follows the menu: from primer design to the last tool
    PREVIEW_TOOLS = (("design", "Startery"), ("oligo", "Oligo"), ("cloning", "Klonowanie"),
                     ("snp", "SNP"), ("methyl", "Metylacja"), ("dpcr", "dPCR"))

    def _proj_root(self):
        """The folder of the project the preview is about."""
        root = getattr(self, "_res_root", "") or ""
        if not root and self.project_open():
            root = self.project_path
        return root if root and os.path.isdir(root) else ""

    def _proj_analyses(self):
        root = self._proj_root()
        if not root:
            return {}
        try:
            return projects.analyses(root)
        except OSError:
            return {}

    def _proj_counts(self):
        """How many analyses each tool has — the counters on the icons."""
        out = {t: len(v) for t, v in self._proj_analyses().items()}
        root = self._proj_root()
        if root:
            out["design"] = len(projects.mode_dirs(root) or {})
        return out

    def _proj_first_tool(self):
        counts = self._proj_counts()
        if counts.get("design"):
            return "design"
        return next((t for t, _l in self.PREVIEW_TOOLS if counts.get(t)), "design")

    def _proj_ref(self):
        """A reference to the project being viewed: the name and the creation date."""
        root = self._proj_root()
        if not root:
            return {}
        meta = projects.load(root) or {}
        return runs.project_ref({"name": meta.get("name") or os.path.basename(root),
                                 "created": meta.get("created", "")})

    def _proj_linked(self):
        """The sets of the standalone tools pinned to this project."""
        try:
            return runs.for_project(self._projects_base(), self._proj_ref())
        except OSError:
            return []

    def _proj_linked_build(self, card):
        """The container for "Related analyses" — the content is drawn by
        _proj_linked_render."""
        self.proj_linked = ctk.CTkFrame(card, fg_color="transparent", height=1,
                                        corner_radius=0)
        self.proj_linked.pack(fill="x", padx=18, pady=(0, 10))
        self._proj_linked_render()

    def _proj_linked_render(self):
        """The analyses that belong to this project but lie outside it.

        The project does not store them — they are the ones that remember what
        they were about — so the program finds them by going through the
        descriptions of the sets. A click opens a set in its tool.
        """
        f = getattr(self, "proj_linked", None)
        if f is None or not f.winfo_exists():
            return
        for w in f.winfo_children():
            w.pack_forget()
        f.update_idletasks()
        for w in f.winfo_children():
            w.destroy()
        items = self._proj_linked()
        if not items:
            return                       # nothing is pinned — without an empty row
        labels = dict(self.NAV_ITEMS)
        ctk.CTkLabel(f, text="Powiązane analizy (poza projektem):", font=_font(11),
                     text_color=MUTED).pack(side="left", padx=(0, 8))
        for it in items[:6]:
            ctk.CTkButton(
                f, text=f" {it['name']} · {it['n']}", image=self._nav_img(it["tool"], 16),
                compound="left", font=_font(11), height=28, corner_radius=8, width=10,
                fg_color=CARD2, hover_color=BRAND_H, text_color=INK, border_width=1,
                border_color=LINE,
                command=lambda t=it["tool"], n=it["name"]: self._proj_linked_open(t, n)).pack(
                side="left", padx=(0, 6))
            ctk.CTkLabel(f, text=tr(labels.get(it["tool"], it["tool"])), font=_font(10),
                         text_color=MUTED).pack(side="left", padx=(0, 10))
        if len(items) > 6:
            ctk.CTkLabel(f, text=f"+{len(items) - 6}", font=_font(11),
                         text_color=MUTED).pack(side="left")

    def _proj_linked_open(self, tool, name):
        """Opens a related set in its tool — the analyses stay where they are."""
        self.show(tool)
        self._run_use(tool, name)
        self._run_adopt(tool)
        self._run_refresh(tool)

    def _proj_strip_build(self, card):
        """The container for the icon bar — the content is drawn by
        _proj_strip_render."""
        self.proj_tools = ctk.CTkFrame(card, fg_color="transparent")
        self.proj_tools.pack(fill="x", padx=18, pady=(0, 14))
        self._proj_strip_render()

    def _proj_strip_render(self):
        """The tool icons with a counter of analyses; a click shows the tool's
        analyses."""
        strip = getattr(self, "proj_tools", None)
        if strip is None or not strip.winfo_exists():
            return
        for w in strip.winfo_children():
            w.pack_forget()
        strip.update_idletasks()
        for w in strip.winfo_children():
            w.destroy()
        counts, cur = self._proj_counts(), getattr(self, "_proj_tool", None)
        # the standalone tools save themselves in their own place, not in the project — in the bar
        # we show them only when this project has something left from them (old analyses),
        # so as not to promise a place that nothing will land in any more
        for tool, label in [(t, lb) for t, lb in self.PREVIEW_TOOLS
                            if t == "design" or counts.get(t)]:
            n = counts.get(tool, 0)
            on = tool == cur
            ctk.CTkButton(
                strip, text=f" {tr(label)} {n}", image=self._nav_img(tool, 18),
                compound="left", width=10, height=34, corner_radius=10,
                fg_color=(BRAND if on else (CARD2 if n else "transparent")),
                hover_color=(BRAND_H if on else CARD2), border_width=1,
                border_color=(BRAND if (on or n) else LINE),
                text_color=(INK if (on or n) else MUTED), font=_font(12),
                command=lambda t=tool: self.proj_tool_open(t)).pack(side="left", padx=(0, 8))
        ghost_button(strip, "Pobierz wszystko ⤓", self._proj_download_all, width=170).pack(
            side="right")

    def proj_tool_open(self, tool):
        self._covered_ui(lambda: self._proj_tool_render(tool), page="results")

    def _proj_tool_render(self, tool):
        """The analyses of one tool in the results window: what went in, and the
        download."""
        self._proj_tool = tool
        self._proj_strip_render()
        if tool == "design":
            if self.results:
                return self._select_gene(getattr(self, "_sel_idx", 0) or 0)
            return self._empty_detail(L(
                "Ten projekt nie ma jeszcze projektowania starterów — uruchom je na stronie "
                "„Projektowanie”.",
                "This project has no primer design yet — run it on the “Design” page."))
        from gyracore_primer.assays import results as R
        for w in self.detail.winfo_children():
            w.destroy()
        items = self._proj_analyses().get(tool) or []
        name = R.TOOLS.get(tool, (tool, tool))[1 if i18n.LANG == "en" else 0]
        head = ctk.CTkFrame(self.detail, fg_color="transparent")
        head.pack(fill="x", pady=(0, 10))
        ctk.CTkLabel(head, text="", image=self._nav_img(tool, 26)).pack(side="left", padx=(0, 10))
        ctk.CTkLabel(head, text=name, font=_font(24, "bold"), text_color=INK).pack(side="left")
        count = self._n_analyses(len(items))
        fitwrap(ctk.CTkLabel(head, text=f"   {count}", font=_font(12), text_color=MUTED,
                             anchor="w", justify="left", wraplength=200),
                minw=60).pack(side="left", fill="x", expand=True)
        if not items:
            c = Card(self.detail)
            c.pack(fill="x")
            fitwrap(ctk.CTkLabel(c, text=L(
                "Brak zapisanych analiz tego narzędzia. Policz wynik na jego stronie i kliknij "
                "„Zapisz wynik” — analiza trafi do tego projektu.",
                "No saved analyses from this tool. Compute a result on its page and click "
                "“Save result” — the analysis lands in this project."),
                font=_font(13), text_color=MUTED, anchor="w", justify="left",
                wraplength=400)).pack(fill="x", padx=18, pady=24)
            return
        for it in items:
            self._proj_analysis_card(tool, it)

    @staticmethod
    def _n_analyses(n):
        """Inflection by number: 1 analysis, 2-4 analyses, 5 analyses."""
        if n == 1:
            pl = "1 analiza"
        elif n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14):
            pl = f"{n} analizy"
        else:
            pl = f"{n} analiz"
        return L(f"{pl} w projekcie",
                 f"{n} analysis in the project" if n == 1
                 else f"{n} analyses in the project")

    def _proj_analysis_card(self, tool, it):
        """One saved analysis: the description, the settings and a download of it
        alone."""
        from gyracore_primer.assays import results as R
        c = ctk.CTkFrame(self.detail, fg_color=CARD, corner_radius=12, border_width=1,
                         border_color=LINE)
        c.pack(fill="x", pady=(0, 10), padx=2)
        top = ctk.CTkFrame(c, fg_color="transparent")
        top.pack(fill="x", padx=16, pady=(12, 0))
        title = it.get("label") or it.get("file", "")
        fitwrap(ctk.CTkLabel(top, text=title, font=_font(14, "bold"), text_color=INK,
                             anchor="w", justify="left", wraplength=260),
                minw=80).pack(side="left", fill="x", expand=True)
        Pill(top, it.get("saved", "")[:16] or "—", "info").pack(side="right")
        fitwrap(ctk.CTkLabel(c, text=f"{it.get('file', '')} · {it.get('program', '')}",
                             font=_font(11), text_color=MUTED, anchor="w", justify="left",
                             wraplength=300)).pack(fill="x", padx=16, pady=(2, 0))
        try:
            env_ = R.load(it["path"], tool)
            rows = R.fields(env_, en=(i18n.LANG == "en"))
        except (OSError, ValueError, KeyError):
            rows = []
        for k, v in rows[:8]:
            r = ctk.CTkFrame(c, fg_color="transparent")
            r.pack(fill="x", padx=16, pady=1)
            ctk.CTkLabel(r, text=k, font=_font(10, "bold"), text_color=MUTED, width=110,
                         anchor="w").pack(side="left")
            lb = ctk.CTkLabel(r, text=tr(v), font=_font(11, mono=True), text_color=INK,
                              anchor="w", justify="left", wraplength=260)
            lb.pack(side="left", fill="x", expand=True)
            fitwrap(lb)
        if len(rows) > 8:
            ctk.CTkLabel(c, text=f"… +{len(rows) - 8}", font=_font(10), text_color=MUTED,
                         anchor="w").pack(fill="x", padx=16)
        row = ctk.CTkFrame(c, fg_color="transparent")
        row.pack(fill="x", padx=16, pady=(10, 14))
        ghost_button(row, "Pobierz ⤓", lambda p=it["path"]: self._proj_download(p),
                     width=130).pack(side="left")
        ghost_button(row, "Wczytaj do narzędzia",
                     lambda t=tool, p=it["path"]: self._proj_load_into(t, p),
                     width=180).pack(side="left", padx=(8, 0))
        ghost_button(row, "Przelicz ponownie",
                     lambda t=tool, p=it["path"]: self._proj_recompute(t, p),
                     width=160).pack(side="left", padx=(8, 0))

    def _proj_recompute(self, tool, path):
        """Loads an analysis into its tool and computes it afresh, comparing the
        result.

        The button is here and not on the tool's page: it is the project preview
        that knows the saved analyses, while the tool is there to compute.
        """
        self._proj_load_into(tool, path)
        if self._tool_io().get(tool) is None:
            return
        self.after(260, lambda: self.tool_recompute(tool))

    def _proj_open_file(self):
        """An analysis from a .gcres.json file (e.g. sent by someone) — to be looked
        at and recomputed in its own tool."""
        from gyracore_primer.assays import results as R
        path = filedialog.askopenfilename(
            parent=self, title=tr("Otwórz zapisaną analizę"),
            initialdir=self._tool_dir() or None,
            filetypes=[(tr("Wynik programu"), "*" + R.EXT), (tr("Wszystkie pliki"), "*.*")])
        if not path:
            return
        try:
            saved = R.load(path)
        except (OSError, ValueError) as e:
            messagebox.showerror(APP_NAME, f"{tr('Nie udało się wczytać')}: {e}")
            return
        tool = saved.get("tool", "")
        if tool not in self.TOOL_PAGES:
            messagebox.showinfo(APP_NAME, tr("To narzędzie nie wczytuje zapisanych wyników."))
            return
        self.show(tool)
        if self._tool_io().get(tool) is not None:
            self._tool_use_env(tool, saved)

    def _proj_download(self, path):
        """A download of one analysis: a copy of the file with the input, the settings
        and the result."""
        from gyracore_primer.assays import results as R
        dest = filedialog.asksaveasfilename(
            parent=self, title=tr("Pobierz wynik"), initialfile=os.path.basename(path),
            defaultextension=R.EXT,
            filetypes=[(tr("Wynik programu"), "*" + R.EXT), (tr("Wszystkie pliki"), "*.*")])
        if not dest:
            return
        try:
            shutil.copyfile(path, dest)
        except OSError as e:
            messagebox.showerror(APP_NAME, f"{tr('Nie udało się zapisać')}: {e}")
            return
        if messagebox.askyesno(APP_NAME, f"{tr('Zapisano')}:\n{dest}\n\n"
                               + L("Otworzyć folder?", "Open the folder?")):
            env.open_path(os.path.dirname(dest))

    def _proj_download_all(self):
        """All the results of the project in one ZIP file — together with
        project.json."""
        import zipfile
        root = self._proj_root()
        if not root:
            messagebox.showinfo(APP_NAME, tr("Najpierw wybierz projekt."))
            return
        base = os.path.basename(root.rstrip(os.sep)) or "project"
        dest = filedialog.asksaveasfilename(
            parent=self, title=tr("Pobierz wszystkie wyniki"), defaultextension=".zip",
            initialfile=f"{base}-{time.strftime('%Y%m%d')}.zip",
            filetypes=[("ZIP", "*.zip"), (tr("Wszystkie pliki"), "*.*")])
        if not dest:
            return
        n = 0
        try:
            with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
                for folder, _dirs, files in os.walk(root):
                    for f in sorted(files):
                        full = os.path.join(folder, f)
                        if os.path.normpath(full) == os.path.normpath(dest):
                            continue             # we do not pack the file we are creating right now
                        z.write(full, os.path.join(base, os.path.relpath(full, root)))
                        n += 1
        except OSError as e:
            messagebox.showerror(APP_NAME, f"{tr('Nie udało się zapisać')}: {e}")
            return
        if messagebox.askyesno(APP_NAME, L(f"Zapisano {n} plików:", f"Saved {n} files:")
                               + f"\n{dest}\n\n"
                               + L("Otworzyć folder?", "Open the folder?")):
            env.open_path(os.path.dirname(dest))

    def _proj_load_into(self, tool, path):
        """Loads a saved analysis onto the page of its tool (to be recomputed)."""
        from gyracore_primer.assays import results as R
        try:
            saved = R.load(path, tool)
        except (OSError, ValueError) as e:
            messagebox.showerror(APP_NAME, f"{tr('Nie udało się wczytać')}: {e}")
            return
        self.show(tool)                       # the tool's page registers itself while being built
        if self._tool_io().get(tool) is None:
            messagebox.showinfo(APP_NAME, tr("To narzędzie nie wczytuje zapisanych wyników."))
            return
        self._tool_use_env(tool, saved)

    def _open_project_current(self):
        """On the results page we show the project the user is working in."""
        if self.project_open():
            here = os.path.normpath(self.project_path)
            pr = next((p for p in self.projects
                       if os.path.normpath(p["dir"]) == here), None)
            if pr is not None:
                return self._open_project(pr)
            if os.path.isdir(self.project_path):
                return self.load_results(self.project_path)
        if self.projects:
            return self._open_project(self.projects[0])
        return None

    def _show_project_only(self, root):
        """A project without primer design: the project card and the tool analyses
        alone."""
        self.results, self.results_dir = [], root
        self._res_mode_dirs, self._res_root = {}, root
        meta = projects.load(root) or {}
        pname = meta.get("name") or os.path.basename(root.rstrip(os.sep))
        self._render_project_card(root, meta, {}, None, pname)
        for pr in self.projects:
            if os.path.normpath(pr["dir"]) == os.path.normpath(root):
                self.res_proj.set(pr["name"])
        for w in self.gene_list.winfo_children():
            w.destroy()
        self.gene_btns, self._sel_idx = {}, None
        fitwrap(ctk.CTkLabel(self.gene_list, text=L(
            "Ten projekt nie ma jeszcze zaprojektowanych starterów.",
            "This project has no designed primers yet."), font=_font(11), text_color=MUTED,
            anchor="w", justify="left", wraplength=200)).pack(fill="x", padx=4, pady=8)
        self._proj_tool_render(self._proj_first_tool())
        self.show("results")

    def _open_project(self, pr):
        """Opens a project: the "main variant" version if there is one, otherwise the
        first."""
        dirs = pr.get("mode_dirs") or {}
        for m in ("main", "pan"):
            if m in dirs:
                return self.load_results(dirs[m])
        return self.load_results(pr["dir"])

    def load_results(self, outdir):
        self._covered(lambda: self._load_results(outdir))

    def _covered(self, fn):
        """Loading the results under the cover over the card area — the cards appear
        only once fully drawn."""
        if getattr(self, "_in_covered", False) or not getattr(self, "_ui_ready", False) \
                or getattr(self, "_rebuilding", False) or getattr(self, "_splash", None) \
                or getattr(self, "_pcover", None) is not None:
            return fn()
        self._with_page_cover(fn)

    def _load_results(self, outdir):
        # the version folder in a project -> the parent project and its versions
        root = outdir
        parent = os.path.dirname(os.path.normpath(outdir))
        if projects.is_mode_dir(os.path.basename(os.path.normpath(outdir))) \
                and (projects.load(parent) or projects.mode_dirs(parent)):
            root = parent
        try:
            items = report.collect(outdir)
        except OSError as e:
            messagebox.showerror(APP_NAME, f"Nie można odczytać wyników: {e}")
            return
        if not items:
            if projects.load(root) or os.path.isdir(projects.tools_dir(root)):
                # a project without primer design: the analyses of the extra tools alone
                return self._show_project_only(root)
            messagebox.showinfo(APP_NAME, L(
                "W tym folderze nie ma wyników programu (brak plików primers.json "
                "i folderu tools).",
                "This folder holds no results from this program (no primers.json files "
                "and no tools folder)."))
            return
        self.results, self.results_dir = items, outdir
        meta = projects.load(root) or {}
        pname = meta.get("name") or os.path.basename(root.rstrip(os.sep))
        mdirs = projects.mode_dirs(root, meta)
        self._res_mode_dirs = mdirs
        self._res_root = root
        self._proj_tool = "design"
        cur = next((m for m, d in mdirs.items()
                    if os.path.normpath(d) == os.path.normpath(outdir)), items[0].get("mode"))
        self._render_project_card(root, meta, mdirs, cur, pname)
        for pr in self.projects:
            if os.path.normpath(pr["dir"]) == os.path.normpath(root):
                self.res_proj.set(pr["name"])
        for w in self.gene_list.winfo_children():
            w.destroy()
        self.gene_btns = {}
        for i, d in enumerate(items):
            p0 = (d.get("pairs") or [None])[0]
            state = ("ok" if p0 and p0.get("recommended") else
                     "warn" if p0 and p0.get("spec_ok") else "bad")
            col = {"ok": OK, "warn": WARN, "bad": BAD}[state]
            sub = (f"{p0['product_size']} bp · {report.st_label(p0.get('offtarget_status', ''))}"
                   if p0 else d.get("status", "").replace("_", " "))
            b = ctk.CTkButton(self.gene_list, text=f"  {d.get('symbol')}\n  {sub}",
                              anchor="w", height=48, corner_radius=10, fg_color="transparent",
                              hover_color=CARD2, text_color=INK, font=_font(13),
                              command=lambda k=i: self.select_gene(k))
            b.pack(fill="x", pady=2)
            try:
                b._text_label.configure(justify="left")
            except AttributeError:
                pass
            b.configure(border_width=0)
            b.dot_color = col
            self.gene_btns[i] = b
            b.configure(text_color=INK)
            b.configure(image=self._dot(col))
        self.select_gene(0)
        self.show("results")

    def _dot(self, color):
        c = color[1] if ctk.get_appearance_mode() == "Dark" else color[0]
        im = Image.new("RGBA", (12, 12), (0, 0, 0, 0))
        from PIL import ImageDraw
        ImageDraw.Draw(im).ellipse((1, 1, 11, 11), fill=c)
        return ctk.CTkImage(im, im, (10, 10))

    def _gene_json(self, symbol=""):
        """The file with the gene result in the strategy being viewed."""
        sym = symbol or (self.sel_gene or {}).get("symbol", "")
        return os.path.join(self.results_dir or "", sym, "primers.json")

    def _gene_versions_row(self, parent, d):
        """The previous versions of the result of this gene.

        They appear when the same gene was computed again and **something else
        came out** (newer data, another version of the program, changed
        settings). When the same thing comes out, nothing is added — so the mere
        presence of this row means something.
        """
        from gyracore_primer.assays import results as R
        path = self._gene_json(d.get("symbol", ""))
        try:
            vers = R.version_list(path)
        except OSError:
            vers = []
        if not vers:
            return
        box = ctk.CTkFrame(parent, fg_color="transparent")
        box.pack(fill="x", pady=(0, 8))
        ctk.CTkLabel(box, text=L(f"Poprzednie wersje wyniku ({len(vers)})",
                                 f"Previous versions of the result ({len(vers)})"),
                     font=_font(11, "bold"), text_color=MUTED, anchor="w").pack(fill="x")
        for v in vers[:6]:
            r = ctk.CTkFrame(box, fg_color="transparent")
            r.pack(fill="x", pady=1)
            ctk.CTkLabel(r, text=f"⤷ {v['when']}"
                                 + (f" · {v['program']}" if v.get("program") else ""),
                         font=_font(11), text_color=MUTED, anchor="w").pack(side="left")
            ghost_button(r, "Usuń", lambda p_=v["path"]: self._gene_version_drop(p_),
                         width=64, height=26).pack(side="right")
            ghost_button(r, "Pobierz ⤓", lambda p_=v["path"]: self._gene_version_save(p_),
                         width=100, height=26).pack(side="right", padx=(0, 6))
            ghost_button(r, "Co się zmieniło",
                         lambda p_=v["path"], s_=d.get("symbol", ""):
                         self._gene_version_diff(p_, s_),
                         width=136, height=26).pack(side="right", padx=(0, 6))

    def _gene_version_diff(self, path, symbol):
        """How this version differs from the current result of the gene."""
        from gyracore_primer.assays import results as R
        try:
            with open(path, encoding="utf-8") as fh:
                old = json.load(fh)
            with open(self._gene_json(symbol), encoding="utf-8") as fh:
                now = json.load(fh)
        except (OSError, ValueError) as e:
            messagebox.showerror(APP_NAME, f"{tr('Nie udało się wczytać')}: {e}")
            return
        diff = [tr(x) for x in R.changes(old, now)]
        if not diff:
            messagebox.showinfo(APP_NAME, tr("Ta wersja niczym się nie różni "
                                             "od obecnego wyniku."))
            return
        more = (f"\n… +{len(diff) - 20}" if len(diff) > 20 else "")
        messagebox.showinfo(APP_NAME, L("Ta wersja a obecny wynik:", "This version vs. the "
                                        "current result:") + "\n\n"
                            + "\n".join(diff[:20]) + more)

    def _gene_version_save(self, path):
        """A copy of a set-aside version outside the project (e.g. to be sent)."""
        dest = filedialog.asksaveasfilename(
            parent=self, title=tr("Pobierz wynik"), initialfile=os.path.basename(path),
            defaultextension=".json",
            filetypes=[(tr("Plik JSON"), "*.json"), (tr("Wszystkie pliki"), "*.*")])
        if not dest:
            return
        try:
            shutil.copyfile(path, dest)
        except OSError as e:
            messagebox.showerror(APP_NAME, f"{tr('Nie udało się zapisać')}: {e}")

    def _gene_version_drop(self, path):
        """Deletes one set-aside version of a gene result — the current result
        stays."""
        from gyracore_primer.assays import results as R
        if not messagebox.askyesno(APP_NAME, tr("Usunąć tę wersję wyniku?")):
            return
        if not R.delete_version(path):
            messagebox.showwarning(APP_NAME, tr("Nie udało się usunąć tej wersji."))
        idx = getattr(self, "_sel_idx", None)
        if idx is not None:
            self.select_gene(idx)

    def select_gene(self, idx):
        return self._covered(lambda: self._select_gene(idx))

    def _select_gene(self, idx):
        if not self.results:
            return
        for i, b in self.gene_btns.items():
            b.configure(fg_color=CARD2 if i == idx else "transparent")
        d = self.results[idx]
        self.sel_gene, self._sel_idx = d, idx
        for w in self.detail.winfo_children():
            w.destroy()
        pan = d.get("mode") == "pan"
        # the header
        top = ctk.CTkFrame(self.detail, fg_color="transparent")
        top.pack(fill="x")
        ctk.CTkLabel(top, text=d.get("symbol", ""), font=_font(26, "bold"),
                     text_color=INK).pack(side="left")
        fitwrap(ctk.CTkLabel(top, text=f"   Gene ID {d.get('gene_id')} · "
                                       f"{report.gene_label(d)}",
                             font=_font(12), text_color=MUTED, anchor="w", justify="left",
                             wraplength=200), minw=60).pack(side="left", fill="x", expand=True)
        bar = ctk.CTkFrame(self.detail, fg_color="transparent")
        bar.pack(fill="x", pady=(6, 10))
        primary_button(bar, "Pobierz raport ⤓", self.export_gene, width=160).pack(side="left")
        ghost_button(bar, "Otwórz raport", lambda: self._open_gene_file("report.html"),
                     width=120).pack(side="left")
        ghost_button(bar, "Excel", lambda: self._open_gene_file("primers.xlsx"), width=80).pack(
            side="left", padx=6)
        self._gene_versions_row(self.detail, d)
        # KPI
        kp = ctk.CTkFrame(self.detail, fg_color="transparent")
        kp.pack(fill="x")
        items = [("Referencja" if pan else "Wariant główny", d.get("main_accession") or "—",
                  d.get("main_label", "")), ("Warianty", d.get("n_transcripts", 0), "")]
        if d.get("target_kind") == "dna":
            prs = d.get("pairs") or []
            items = [("Region DNA", d.get("dna_locus") or d.get("main_accession") or "—",
                      L("współrzędne w genomie", "genome coordinates") if d.get("dna_locus")
                      else L("wklejona sekwencja", "pasted sequence")),
                     ("Pary", len(prs), ""),
                     (L("Bez innych miejsc w genomie", "No other genome sites"),
                      sum(1 for p in prs if p.get("offtarget_status") == "ok"), "")]
        elif pan:
            items += [("Docelowe", d.get("n_targets", 0), ""),
                      ("Złącza wspólne", f"{d.get('n_common_junctions', 0)}/{d.get('n_junctions', 0)}", ""),
                      ("Pan-izoformowe", d.get("n_specific", 0), "")]
        else:
            items += [("Złącza unikalne", f"{d.get('n_unique_junctions', 0)}/{d.get('n_junctions', 0)}", ""),
                      ("Tylko wariant gł.", d.get("n_specific", 0), "")]
        items.append(("Rekomendowane", d.get("n_recommended", 0), ""))
        for i, (k, v, s) in enumerate(items):
            kp.grid_columnconfigure(i, weight=1, uniform="k")
            c = ctk.CTkFrame(kp, fg_color=CARD, corner_radius=12, border_width=1,
                             border_color=BRAND if i == len(items) - 1 else LINE)
            c.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 6, 0))
            fitwrap(ctk.CTkLabel(c, text=k.upper(), font=_font(10, "bold"), text_color=MUTED,
                                 anchor="w", justify="left", wraplength=60), minw=30).pack(
                fill="x", padx=12, pady=(10, 0))
            fitwrap(ctk.CTkLabel(c, text=str(v), font=_font(14 if len(str(v)) > 8 else 22, "bold"),
                                 text_color=INK, anchor="w", justify="left", wraplength=60),
                    minw=30).pack(fill="x", padx=12)
            fitwrap(ctk.CTkLabel(c, text=s, font=_font(10), text_color=MUTED, anchor="w",
                                 justify="left", wraplength=60), minw=30).pack(
                fill="x", padx=12, pady=(0, 8))
        if d.get("status") != "ok" or d.get("note"):
            bad = d.get("status") != "ok"
            n = ctk.CTkFrame(self.detail, fg_color=BADBG if bad else WARNBG, corner_radius=10)
            n.pack(fill="x", pady=(12, 0))
            fitwrap(ctk.CTkLabel(n, text=(f"Status: {d.get('status')}. " if bad else "Uwagi: ")
                                 + (d.get("note") or ""), text_color=BAD if bad else WARN,
                                 font=_font(12), wraplength=300, justify="left",
                                 anchor="w")).pack(fill="x", padx=14, pady=10)
        if not d.get("checked") and report.db_links(d):
            self._db_links_row(d)
        if d.get("pairs"):
            self._lab_box = ctk.CTkFrame(self.detail, fg_color="transparent")
            self._lab_box.pack(fill="x")
            self._lab_card(self._lab_box, d, d["pairs"][0])
            self._pairs_table(d)

    def _db_links_row(self, d):
        """The databases of ready pairs (PrimerBank, qPrimerDB) — clickable links."""
        import webbrowser
        row = ctk.CTkFrame(self.detail, fg_color=CARD2, corner_radius=10)
        row.pack(fill="x", pady=(12, 0))
        ctk.CTkLabel(row, text="Gotowe pary w bazach:", font=_font(12, "bold"),
                     text_color=MUTED).pack(side="left", padx=(14, 8), pady=8)
        for name, url, _desc in report.db_links(d):
            lk = ctk.CTkLabel(row, text=name + " ↗", font=_font(12, "bold"),
                              text_color=BRAND_LIGHT, cursor="hand2")
            lk.pack(side="left", padx=(0, 12))
            lk.bind("<Button-1>", lambda _e=None, u=url: webbrowser.open(u))
        sym = d.get("symbol") or ""
        fitwrap(ctk.CTkLabel(row, text=L(f"znalezioną parę wpisz w „Geny” jako „{sym} F R”, "
                                         "a program ją sprawdzi",
                                         f"enter a pair you find in “Genes” as “{sym} F R” and "
                                         "the program will check it"),
                             font=_font(11), text_color=MUTED, anchor="w", justify="left",
                             wraplength=200), minw=80).pack(side="left", fill="x", expand=True,
                                                            padx=(0, 12), pady=8)

    def _lab_card(self, parent, d, p):
        c = Card(parent)
        c.pack(fill="x", pady=(12, 0))
        top = ctk.CTkFrame(c, fg_color="transparent")
        top.pack(fill="x", padx=18, pady=(14, 6))
        ctk.CTkLabel(top, text=f"Karta laboratoryjna — para #{p['rank']}"
                     + (f" · {p.get('user_name')}" if p.get("user_pair") else ""),
                     font=_font(16, "bold"), text_color=INK).pack(side="left")
        if p.get("user_pair"):
            Pill(top, L("TWOJA PARA — SPRAWDZENIE", "YOUR PAIR — CHECK"), "info").pack(
                side="left", padx=(10, 0))
        Pill(top, "REKOMENDOWANA" if p.get("recommended") else "niepełna weryfikacja",
             "ok" if p.get("recommended") else "warn").pack(side="left", padx=10)
        prim = ctk.CTkFrame(c, fg_color="transparent")
        prim.pack(fill="x", padx=18)
        prim.grid_columnconfigure((0, 1), weight=1, uniform="p")
        for i, (lab, seq, ln, gc_pct, tm, ex) in enumerate((
                ("FORWARD 5′→3′", p["left_seq"], p["left_len"], p["left_gc"], p["left_tm"],
                 p.get("left_exons")),
                ("REVERSE 5′→3′", p["right_seq"], p["right_len"], p["right_gc"], p["right_tm"],
                 p.get("right_exons")))):
            f = ctk.CTkFrame(prim, fg_color=CARD2, corner_radius=12)
            f.grid(row=0, column=i, sticky="nsew", padx=(0, 6) if i == 0 else (6, 0))
            hr = ctk.CTkFrame(f, fg_color="transparent")
            hr.pack(fill="x", padx=12, pady=(10, 0))
            ctk.CTkLabel(hr, text=lab, font=_font(10, "bold"), text_color=MUTED).pack(side="left")
            ctk.CTkButton(hr, text="kopiuj", width=60, height=22, corner_radius=6,
                          fg_color="transparent", border_width=1, border_color=LINE,
                          text_color=INK, hover_color=CARD, font=_font(11),
                          command=lambda s=seq: self._copy(s)).pack(side="right")
            fitwrap(ctk.CTkLabel(f, text=seq, font=_font(17, mono=True), text_color=INK,
                                 anchor="w", wraplength=200)).pack(fill="x", padx=12, pady=(4, 0))
            fitwrap(ctk.CTkLabel(f, text=f"{ln} nt · GC {gc_pct}% · Tm {tm} °C · {ex}",
                                 font=_font(11), text_color=MUTED, anchor="w", justify="left",
                                 wraplength=150), minw=60).pack(fill="x", padx=12, pady=(0, 10))
        lab = d.get("lab") or {}
        ta = min(p.get("left_tm_lab") or 0, p.get("right_tm_lab") or 0)
        rows = []
        if p.get("user_pair"):
            rows.append(("Uwagi do pary", "\n".join("• " + tr(x) for x in p.get("user_notes"))
                         if p.get("user_notes") else L("brak — para spełnia kryteria profilu",
                                                      "none — the pair meets the profile criteria")))
            if p.get("user_warnings"):
                rows.append(("Ostrzeżenia", "\n".join("• " + tr(x) for x in p["user_warnings"])))
            if p.get("user_info"):
                rows.append(("Informacje", "\n".join("• " + tr(x) for x in p["user_info"])))
        rows += [
            ("Amplikon", (f"{p['product_size']} bp na {p.get('template_acc') or d.get('main_accession')} (poz. "
                          f"{p['left_start'] + 1}–{p['right_start'] + 1}); Tm ≈ {p.get('product_tm')} °C")
             if p.get("product_size") else L("brak produktu na wariantach genu",
                                             "no product on the gene's variants")),
            ("Ochrona przed gDNA", p.get("gdna_text", "")),
            ("Kryterium strategii", p.get("spec_text", "")),
            ("Off-target (RNA) / gDNA", f"{report.st_label(p.get('offtarget_status', ''))} / "
                                        f"{report.st_label(p.get('gdna_status', ''))}"),
            *([("Gospodarz", report.st_label(p.get("host_status", ""))
                + ("\n" + "\n".join(p.get("host_hits")[:4]) if p.get("host_hits") else ""))]
              if not (p.get("host_status") or "not_run").startswith("not_run") else []),
            ("Tm w warunkach reakcji", f"F {p.get('left_tm_lab')} °C · R {p.get('right_tm_lab')} °C "
                                       f"(Mg²⁺ {lab.get('mg', '?')} mM, starter {lab.get('primer_nm', '?')} nM)"),
            ("Temperatura przyłączania", f"gradient ok. {ta - 6:.0f}–{ta:.0f} °C"),
        ]
        at = report.assay_texts(p, lab)
        rows += [("SNP (dbSNP)", at["snp"][0]),
                 ("Struktura amplikonu", at["struct"][0]),
                 ("Krzywa topnienia", at["melt"][0])]
        if "probe" in at:
            rows.append(("Sonda (TaqMan) 5′→3′", at["probe"][0]))
        if p.get("amplicon_seq"):
            sq = p["amplicon_seq"]
            rows.append(("Sekwencja amplikonu",
                         " ".join(sq[i:i + 10] for i in range(0, len(sq), 10))))
        rows.append(("Kontrole", "NTC z krzywą topnienia · −RT · krzywa standardowa · hot-start"))
        state = {"SNP (dbSNP)": at["snp"][1], "Struktura amplikonu": at["struct"][1],
                 "Krzywa topnienia": at["melt"][1]}
        kv = ctk.CTkFrame(c, fg_color="transparent")
        kv.pack(fill="x", padx=18, pady=(10, 14))
        kv.grid_columnconfigure(1, weight=1)
        for r, (k, v) in enumerate(rows):
            ctk.CTkLabel(kv, text=k, font=_font(12), text_color=MUTED, anchor="w").grid(
                row=r, column=0, sticky="nw", padx=(0, 16), pady=2)
            col = INK
            if k == "Kryterium strategii":
                col = OK if p.get("spec_ok") else BAD
            elif k == "Uwagi do pary":
                col = BAD if p.get("user_notes") else OK
            elif k == "Ostrzeżenia":
                col = WARN
            elif k in state:
                col = {"ok": INK, "warn": WARN, "bad": BAD}[state[k]]
            if v.startswith("• "):           # lista uwag: punkt w swojej kolumnie
                box = ctk.CTkFrame(kv, fg_color="transparent", height=1)
                for it in v.split("\n"):
                    bullet_row(box, it[2:] if it.startswith("• ") else it,
                               col, 12, 290).pack(fill="x", pady=1)
                box.grid(row=r, column=1, sticky="we", pady=2)
                continue
            fitwrap(ctk.CTkLabel(kv, text=v, font=_font(12), text_color=col, anchor="w",
                                 justify="left", wraplength=300)).grid(
                row=r, column=1, sticky="we", pady=2)
        if p.get("melt_curve"):
            self._melt_chart(c, p)

    @staticmethod
    def _open_url(url):
        import webbrowser
        try:
            webbrowser.open(url)
        except Exception:                                    # noqa: BLE001
            pass

    def _melt_chart(self, parent, p):
        """The predicted melting curve (-dF/dT) with the peaks marked; on hover — the
        temperature and the height of the curve."""
        curve = p.get("melt_curve") or []
        if len(curve) < 5:
            return
        sc = _wscale(self)
        box = ctk.CTkFrame(parent, fg_color=CARD2, corner_radius=12)
        box.pack(fill="x", padx=18, pady=(0, 14))
        ctk.CTkLabel(box, text="Przewidziana krzywa topnienia (−dF/dT)", font=_font(12, "bold"),
                     text_color=INK, anchor="w").pack(fill="x", padx=12, pady=(10, 0))
        H = int(150 * sc)
        cv = tk.Canvas(box, height=H, bg="#221B3A", highlightthickness=0, bd=0)
        cv.pack(fill="x", padx=12, pady=(4, 2))
        tip = ctk.CTkLabel(box, text="", font=_font(11), text_color=MUTED, anchor="w")
        tip.pack(fill="x", padx=12)
        fitwrap(ctk.CTkLabel(box, text="Liczy się liczba i rozstaw pików; położenie zależy od "
                                       "buforu i barwnika (±2–3 °C). Model Polanda–Scheragi.",
                             font=_font(11), text_color=MUTED, anchor="w", justify="left",
                             wraplength=300)).pack(fill="x", padx=12, pady=(0, 10))
        t_lo, t_hi = curve[0][0], curve[-1][0]
        span = max(1e-6, t_hi - t_lo)

        def draw(_e=None):
            cv.delete("all")
            W = max(200, cv.winfo_width())
            x0, x1, y0, y1 = int(30 * sc), W - int(10 * sc), int(18 * sc), H - int(20 * sc)
            X = lambda t: x0 + (t - t_lo) / span * (x1 - x0)          # noqa: E731
            Y = lambda v: y1 - max(0.0, v) * (y1 - y0)                 # noqa: E731
            fnt = ("TkDefaultFont", max(7, int(8 * sc)))
            for t in range(int(t_lo // 5 + 1) * 5, int(t_hi) + 1, 5):
                cv.create_line(X(t), y0, X(t), y1, fill="#30274F")
                cv.create_text(X(t), y1 + int(9 * sc), text=str(t), fill="#A99FC8", font=fnt)
            cv.create_line(x0, y1, x1, y1, fill="#A99FC8")
            pts = []
            for t, v in curve:
                pts += [X(t), Y(v)]
            cv.create_line(*pts, fill="#B08CFF", width=max(2, int(2 * sc)), smooth=True)
            for k, pk in enumerate((p.get("melt_peaks") or [])[:3]):
                if k and pk.get("h", 0) < 0.08:
                    continue
                cx, cy = X(pk["t"]), Y(pk["h"])
                r = 4 * sc
                cv.create_oval(cx - r, cy - r, cx + r, cy + r, fill="#B08CFF", outline="#221B3A",
                               width=2)
                cv.create_text(cx, cy - 10 * sc, text=f"{pk['t']} °C", fill="#EEEAF8",
                               font=("TkDefaultFont", max(7, int(8 * sc)), "bold"))
            cv._geom = (x0, x1, y0, y1)

        def motion(e):
            g = getattr(cv, "_geom", None)
            if not g or not (g[0] <= e.x <= g[1]):
                return
            t = t_lo + (e.x - g[0]) / (g[1] - g[0]) * span
            best = min(curve, key=lambda q: abs(q[0] - t))
            cv.delete("cross")
            x = g[0] + (best[0] - t_lo) / span * (g[1] - g[0])
            cv.create_line(x, g[2], x, g[3], fill="#A99FC8", dash=(3, 3), tags="cross")
            tip.configure(text=f"{best[0]:.1f} °C · {round(best[1] * 100)} %")

        cv.bind("<Configure>", draw)
        cv.bind("<Motion>", motion)
        cv.bind("<Leave>", lambda _e: (cv.delete("cross"), tip.configure(text="")))

    def _pairs_table(self, d):
        c = Card(self.detail, "Wszystkie pary starterów",
                 "Kliknij parę, aby zobaczyć jej kartę laboratoryjną powyżej.")
        c.pack(fill="x", pady=(12, 0))
        box = ctk.CTkFrame(c, fg_color="transparent")
        box.pack(fill="x", padx=12, pady=(10, 6))
        self._pair_rows = []
        for p in d["pairs"]:
            st = "ok" if p.get("recommended") else ("warn" if p.get("spec_ok") else "bad")
            col = {"ok": OK, "warn": WARN, "bad": BAD}[st]
            row = ctk.CTkFrame(box, fg_color=CARD2, corner_radius=10)
            row.pack(fill="x", pady=3)
            row.grid_columnconfigure(2, weight=1)
            ctk.CTkFrame(row, fg_color=col, width=4, height=10, corner_radius=2).grid(
                row=0, column=0, rowspan=2, sticky="ns", padx=(6, 0), pady=6)
            num = ctk.CTkLabel(row, text=("★ " if p.get("recommended") else "") + str(p["rank"]),
                               font=_font(13, "bold"), text_color=col, width=40, anchor="w")
            num.grid(row=0, column=1, rowspan=2, sticky="nw", padx=(8, 4), pady=(8, 0))
            seqs = fitwrap(ctk.CTkLabel(row, text=f"F  {p['left_seq']}\nR  {p['right_seq']}",
                                        font=_font(12, mono=True), text_color=INK,
                                        justify="left", anchor="w", wraplength=200), minw=60)
            seqs.grid(row=0, column=2, sticky="we", pady=(8, 0))
            jk = {"EEJ": f"EEJ {p.get('eej_primer')} {p.get('junction_1based')}",
                  "intron": f"intron {p.get('junction_1based')}"}.get(
                p.get("junction_kind"), L("brak ochrony gDNA", "no gDNA protection"))
            det = " · ".join(([p.get("user_name") or "",
                               L(f"uwagi: {len(p.get('user_notes') or [])}",
                                 f"issues: {len(p.get('user_notes') or [])}")]
                              + ([L(f"ostrzeżenia: {len(p['user_warnings'])}",
                                    f"warnings: {len(p['user_warnings'])}")]
                                 if p.get("user_warnings") else [])
                              if p.get("user_pair") else []) + [
                f"{p['product_size']} bp", f"Tm {p.get('left_tm_lab')}/{p.get('right_tm_lab')} °C",
                jk, self._spec_short(p).replace("\n", " "),
                "off-target: " + report.st_label(p.get("offtarget_status", "")),
                "gDNA: " + report.st_label(p.get("gdna_status", "")),
                *([L("gospodarz: ", "host: ") + report.st_label(p.get("host_status", ""))]
                  if not (p.get("host_status") or "not_run").startswith("not_run") else []),
                "SNP: " + report.st_label(p.get("snp_status") or "not_run")])
            info = fitwrap(ctk.CTkLabel(row, text=det, font=_font(11), text_color=MUTED,
                                        justify="left", anchor="w", wraplength=200), minw=60)
            info.grid(row=1, column=2, sticky="we", pady=(2, 8))
            cp = ctk.CTkButton(row, text="kopiuj", width=60, height=24, corner_radius=6,
                               fg_color="transparent", border_width=1, border_color=LINE,
                               text_color=INK, hover_color=CARD, font=_font(11),
                               command=lambda pp=p: self._copy(
                                   f"{d.get('symbol')}_F\t{pp['left_seq']}\n"
                                   f"{d.get('symbol')}_R\t{pp['right_seq']}"))
            cp.grid(row=0, column=3, rowspan=2, sticky="ne", padx=8, pady=8)
            for w in (row, num, seqs, info):
                w.bind("<Button-1>", lambda _e=None, pp=p: self._covered(
                    lambda: self._show_pair(d, pp)))
                try:
                    w.configure(cursor="hand2")
                except (tk.TclError, ValueError):
                    pass
        legend = ctk.CTkFrame(c, fg_color="transparent")
        legend.pack(fill="x", padx=12, pady=(0, 12))
        # the legend: each colour on a separate line (it does not stick out of the card in a narrow window)
        for txt, kind in (("★ rekomendowana", "ok"),
                          ("kryterium spełnione, off-target/gDNA niesprawdzone lub wykryte",
                           "warn"),
                          ("kryterium niespełnione", "bad")):
            ln = ctk.CTkFrame(legend, fg_color="transparent")
            ln.pack(fill="x", pady=1)
            ctk.CTkFrame(ln, fg_color={"ok": OK, "warn": WARN, "bad": BAD}[kind], width=12,
                         height=12, corner_radius=3).pack(side="left", padx=(2, 8))
            fitwrap(ctk.CTkLabel(ln, text=txt, font=_font(11), text_color=MUTED, anchor="w",
                                 justify="left", wraplength=200)).pack(side="left", fill="x",
                                                                       expand=True)

    @staticmethod
    def _spec_short(p):
        if p.get("mode") == "pan":
            n = len(p.get("covered_variants") or []) + len(p.get("missed_variants") or [])
            return (f"wszystkie\nwarianty ({len(p.get('covered_variants') or [])}/{n})"
                    if p.get("pan_isoform") else
                    f"brak na\n{len(p.get('missed_variants') or [])}/{n} wariantach")
        return "tylko wariant\ngłówny" if p.get("main_specific") else "także inne\nwarianty"

    def _show_pair(self, d, p):
        """Karta laboratoryjna dla pary wybranej w tabeli."""
        for w in self._lab_box.winfo_children():
            w.destroy()
        self._lab_card(self._lab_box, d, p)

    def _copy(self, text):
        self.clipboard_clear()
        self.clipboard_append(text)
        self.prog_label.configure(text="Skopiowano do schowka.")
        self._toast("Skopiowano do schowka")

    def _toast(self, text, ms=1800):
        """A short message in the bottom right corner of the window."""
        try:
            t = ctk.CTkLabel(self.main, text=f"  ✓  {text}  ", fg_color=BRAND,
                             text_color="#FFFFFF", corner_radius=10, font=_font(12, "bold"),
                             height=32)
            t.place(relx=1.0, rely=1.0, x=-28, y=-44, anchor="se")
            self.after(ms, t.destroy)
        except tk.TclError:
            pass

    # ── the project card in "Results and preview" ─────────────────────────────
    def _render_project_card(self, root, meta, mdirs, cur_mode, pname):
        card = self.proj_card
        for w in card.winfo_children():
            w.destroy()
        names = {"main": "Wariant główny", "pan": "Pan-izoformowa"}
        body = ctk.CTkFrame(card, fg_color="transparent")
        body.pack(fill="x", padx=18, pady=(14, 12))
        body.grid_columnconfigure(0, weight=1)
        # the left part: the name, the versions, the tiles
        left = ctk.CTkFrame(body, fg_color="transparent")
        left.grid(row=0, column=0, sticky="nsew")
        tr = ctk.CTkFrame(left, fg_color="transparent")
        tr.pack(fill="x")
        ctk.CTkLabel(tr, text=pname, font=_font(20, "bold"), text_color=INK).pack(side="left")
        for m in ("main", "pan"):
            if m in mdirs:
                Pill(tr, names[m], "info").pack(side="left", padx=(10, 0))
        genes = projects.gene_symbols(root)
        st = meta.get("settings") or {}
        tiles = [("GENY", str(len(genes))),
                 ("UTWORZONO", meta.get("created", "—")),
                 ("OSTATNIA ZMIANA", meta.get("updated", "—")),
                 ("WERSJA PROGRAMU", meta.get("program_version", "—"))]
        tg = ctk.CTkFrame(left, fg_color="transparent")
        tg.pack(fill="x", pady=(10, 0))
        for i, (k, v) in enumerate(tiles):
            tg.grid_columnconfigure(i, weight=1, uniform="pt")
            t = ctk.CTkFrame(tg, fg_color=CARD2, corner_radius=12)
            t.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 8, 0))
            fitwrap(ctk.CTkLabel(t, text=k, font=_font(10, "bold"), text_color=MUTED,
                                 anchor="w", justify="left", wraplength=80), minw=30).pack(
                fill="x", padx=12, pady=(8, 0))
            fitwrap(ctk.CTkLabel(t, text=v, font=_font(15, "bold"), text_color=INK,
                                 anchor="w", justify="left", wraplength=80), minw=30).pack(
                fill="x", padx=12, pady=(0, 8))
        gl = ", ".join(genes[:20]) + (f" … (+{len(genes) - 20})" if len(genes) > 20 else "")
        sett = []
        if st:
            sett = [f"profil {st.get('profile', '—')}",
                    f"Mg²⁺ {st.get('lab_mg', '—')} mM", f"starter {st.get('lab_primer_nm', '—')} nM",
                    f"dNTP {st.get('lab_dntp', '—')} mM", f"Ta {st.get('lab_ta', '—')} °C",
                    f"amplikon {st.get('amplicon_min', '—')}–{st.get('amplicon_max', '—')} bp",
                    "dane lokalne" if st.get("source") != "online"
                    else "NCBI online (projekt policzony przed wersją 4.0.0)"]
            if st.get("material") and st["material"] != "standard":
                sett.append(next((k for k, v in self.MATERIALS.items()
                                  if v == st["material"]), st["material"]))
        info = ctk.CTkFrame(left, fg_color="transparent")
        info.pack(fill="x", pady=(10, 0))
        data = projects.data_of(root)
        if data.get("data_version"):
            dtxt = data["data_version"]
            if not projects.data_available(data):
                dtxt += L("  ·  tych plików nie ma już na dysku",
                          "  ·  these files are no longer on disk")
        else:
            dtxt = L("—  (projekt sprzed zapisywania wersji danych)",
                     "—  (project from before data versions were recorded)")
        for lab, val in (("Geny", gl or "—"), ("Ustawienia", " · ".join(sett) or "—"),
                         ("Dane", dtxt), ("Folder", root)):
            r = ctk.CTkFrame(info, fg_color="transparent")
            r.pack(fill="x", pady=1)
            ctk.CTkLabel(r, text=lab, font=_font(11, "bold"), text_color=MUTED, width=90,
                         anchor="w").pack(side="left")
            warn = lab == "Dane" and data.get("data_version") and \
                not projects.data_available(data)
            lb = ctk.CTkLabel(r, text=val, font=_font(12),
                              text_color=WARN if warn else INK, anchor="w",
                              justify="left", wraplength=300)
            lb.pack(side="left", fill="x", expand=True)
            fitwrap(lb)
        # the right part: the actions
        right = ctk.CTkFrame(body, fg_color="transparent")
        right.grid(row=0, column=1, sticky="ne", padx=(16, 0))
        primary_button(right, "Raport projektu ⤓", self.export_index, width=170).pack(fill="x")
        fitwrap(ctk.CTkLabel(right, text=L("PDF drukuje się z raportu",
                                           "PDF is printed from the report"),
                             font=_font(10), text_color=MUTED, anchor="center",
                             justify="center", wraplength=160)).pack(fill="x", pady=(2, 6))
        ghost_button(right, "Dla recenzenta ⤓", self.export_audit,
                     width=170).pack(fill="x", pady=(0, 6))
        ghost_button(right, "Zamówienie oligo ⤓", self.export_order,
                     width=170).pack(fill="x", pady=(0, 6))
        ghost_button(right, "Arkusz walidacji ⤓", self.export_validation,
                     width=170).pack(fill="x", pady=(0, 6))
        ghost_button(right, "Zgodność starterów", self.show_compat,
                     width=170).pack(fill="x", pady=(0, 6))
        ghost_button(right, "Otwórz folder", self._open_results_folder, width=170).pack(fill="x")
        ctk.CTkButton(right, text="Usuń projekt", command=self.delete_project, width=170,
                      height=32, corner_radius=10, fg_color="transparent", hover_color=ALERT,
                      border_width=1, border_color=ALERT_LINE, text_color="#FF9DBC",
                      font=_font(12)).pack(fill="x", pady=(6, 0))
        self._proj_strip_build(card)
        self._proj_linked_build(card)
        # the version switch (when the project has both)
        self.res_mode = None
        if len(mdirs) > 1:
            sw = ctk.CTkFrame(card, fg_color="transparent")
            sw.pack(fill="x", padx=18, pady=(0, 14))
            ctk.CTkLabel(sw, text="Strategia:", font=_font(12), text_color=MUTED).pack(
                side="left", padx=(0, 10))
            self.res_mode = PillSeg(
                sw, values=[names[m] for m in ("main", "pan") if m in mdirs],
                command=self._switch_res_mode)
            self.res_mode.pack(side="left")
            if cur_mode in names:
                self.res_mode.set(names[cur_mode])

    def delete_project(self):
        root = getattr(self, "_res_root", None)
        if not root or not os.path.isdir(root):
            messagebox.showinfo(APP_NAME, "Najpierw wybierz projekt.")
            return
        base = os.path.normpath(self._projects_base())
        if os.path.normpath(os.path.dirname(os.path.normpath(root))) != base:
            messagebox.showwarning(APP_NAME, "Ten folder nie leży w folderze projektów — "
                                             "program go nie usunie. Usuń go ręcznie:\n" + root)
            return
        meta = projects.load(root) or {}
        name = meta.get("name") or os.path.basename(root)
        n = len(projects.gene_symbols(root))
        # the related tool sets lie outside the project: they do not disappear with it,
        # unless the user explicitly asks for that in the window
        linked, also = self._proj_linked(), False
        if linked:
            dlg = ProjectDeleteDialog(self, name, n, root, linked)
            self.wait_window(dlg)
            if not getattr(dlg, "result", None):
                return
            also = bool(getattr(dlg, "also", False))
        elif not messagebox.askyesno(
                APP_NAME, f"Usunąć projekt „{name}”?\n\n{n} gen(ów), wszystkie wyniki i raporty "
                          f"(HTML, PDF, Excel) zostaną trwale usunięte z dysku:\n{root}\n\n"
                          "Tej operacji nie można cofnąć.", icon="warning"):
            return
        left = projects.delete_project(root)
        if also:
            for it in linked:
                left += runs.delete_run(it["dir"])
        if left:
            messagebox.showwarning(
                APP_NAME, L(f"Projekt „{name}” jest usunięty z listy, ale {len(left)} plik(ów) "
                            "jest otwartych w innym programie (np. raport w Excelu albo "
                            "synchronizacja OneDrive) i zostały na dysku. Program usunie je przy "
                            "następnym uruchomieniu.\n\n" + "\n".join(left[:5]),
                            f"Project “{name}” is removed from the list, but {len(left)} file(s) "
                            "are open in another program (e.g. a report in Excel or OneDrive "
                            "sync) and remain on disk. The program will delete them at the next "
                            "start.\n\n" + "\n".join(left[:5])))
        self.results, self.results_dir, self.sel_gene = [], "", None
        self._res_root = None
        for w in self.gene_list.winfo_children():
            w.destroy()
        self._empty_detail("Projekt usunięty. Wybierz inny projekt z listy.")
        for w in self.proj_card.winfo_children():
            w.destroy()
        self.res_title = ctk.CTkLabel(self.proj_card, text=f"Usunięto projekt „{name}”.",
                                      font=_font(13), text_color=MUTED, anchor="w")
        self.res_title.pack(fill="x", padx=18, pady=16)
        # the Design form was showing a deleted project — clear the name, the genes
        # and the settings (the default values), in the saved settings as well
        if self.proj.get().strip().lower() == name.lower() or \
                (self.cfg.get("project") or "").strip().lower() == name.lower():
            self._reset_design_form()
        zamkniety = os.path.normpath(getattr(self, "project_path", "") or "?") \
            == os.path.normpath(root)
        if zamkniety:
            self._project_close()
        self.refresh_projects()
        self.res_proj.set("wybierz projekt…" if self.projects else "— brak projektów —")
        # after an open project is deleted the subordinate pages are locked — leaving
        # the user on such a card would look like the program had frozen
        if zamkniety and self.current in self.PROJECT_PAGES:
            self._project_msg(L(f"Usunięto projekt „{name}”. Wybierz inny albo utwórz nowy.",
                                f"Project “{name}” deleted. Choose another one or create "
                                "a new one."))
            self.after(80, lambda: self.show("project"))

    def _drop_missing_saved_project(self):
        """A project remembered in the settings that is no longer on the disk (e.g.
        deleted by hand or in an older version of the program) — the form goes
        back to the default values instead of showing the name of a project that
        does not exist."""
        if self.busy:
            return
        saved = (self.cfg.get("project") or "").strip()
        if not saved:
            return
        try:
            cur = self.proj.get().strip()
        except (AttributeError, tk.TclError):
            return
        if cur and cur.lower() != saved.lower():
            return                       # the user has typed another name — do not touch it
        exists = any(p["name"].lower() == saved.lower() for p in self.projects) or \
            (bool(projects.safe_name(saved))
             and os.path.isdir(projects.project_dir(self._projects_base(), saved)))
        if not exists:
            self._reset_design_form()

    DESIGN_DEFAULTS = {
        "lab": {"lab_mg": 3.0, "lab_primer_nm": 500.0, "lab_dntp": 0.8, "lab_mv": 50.0,
                "lab_ta": 60.0},
        "params": {"amplicon_min": 70, "amplicon_max": 150, "max_report": 15},
    }

    def _reset_design_form(self):
        """The "Design" form back to the default values (e.g. after the project that
        was set in it has been deleted)."""
        def apply():
            try:
                self.proj.set("")
                for k, v in self.DESIGN_DEFAULTS["lab"].items():
                    self.lab[k].delete(0, "end")
                    self.lab[k].insert(0, str(v))
                for k, v in self.DESIGN_DEFAULTS["params"].items():
                    self.params[k].delete(0, "end")
                    self.params[k].insert(0, str(v))
                self.profile.set("restrykcyjny")
                self._set_material("standard")
                self._set_detection("qpcr")
                self._set_probe_type("standard")
                for box, on in ((self.ignore_pred, False), (self.require_spec, False),
                                (self.snp_box, True), (self.probe_box, False),
                                (self.recompute, False), (self.intronless, False)):
                    box.select() if on else box.deselect()
                self._probe_changed()
                for m in ("pan", "main"):
                    self.modes[m].set(m == "main")
                self._mode_changed()
                self._gene_texts = {"refseq": "", "fasta": "", "dna": ""}
                self._set_genes("")
                self._project_info()
            except (AttributeError, tk.TclError):
                pass
            self.cfg.update({"project": "", "genes": "", "fasta_text": "", "dna_text": "",
                             "modes": ["main"],
                             "mode": "main", "lab": dict(self.DESIGN_DEFAULTS["lab"]),
                             "params": dict(self.DESIGN_DEFAULTS["params"],
                                            profile="restrykcyjny", material="standard",
                                            probe=False, probe_type="standard",
                                            snp_check=True, ignore_predicted=False,
                                            require_spec=False),
                             "intronless": False})
            save_settings(self.cfg)
        self._covered_ui(apply, page="design")

    def _switch_res_mode(self, label):
        m = {"Wariant główny": "main", "Pan-izoformowa": "pan"}.get(label)
        d = (getattr(self, "_res_mode_dirs", None) or {}).get(m)
        if d and os.path.normpath(d) != os.path.normpath(self.results_dir or ""):
            self.load_results(d)

    def _open_project_label(self, label):
        labels = self._project_labels()
        if label in labels:
            self._open_project(self.projects[labels.index(label)])

    def open_results_dialog(self):
        d = filedialog.askdirectory(title="Folder z wynikami (zawiera index.html / summary.tsv)",
                                    initialdir=self.cfg.get("outdir", DEFAULT_OUT))
        if d:
            self.load_results(d)

    def _open_results_folder(self):
        if self.results_dir and os.path.isdir(self.results_dir):
            env.open_path(self.results_dir)

    def _gene_dir(self):
        return os.path.join(self.results_dir, self.sel_gene.get("symbol", "")) if self.sel_gene else ""

    def _open_gene_file(self, name):
        if not self.sel_gene:
            return
        path = os.path.join(self._gene_dir(), name)
        if name == "report.html" and not os.path.isfile(path):
            report.write_gene_reports(os.path.join(self._gene_dir(), "primers.json"))
        if os.path.isfile(path):
            env.open_path(path)
        else:
            messagebox.showinfo(APP_NAME, f"Brak pliku: {path}")

    def export_gene(self):
        """The gene report as HTML. The PDF is made from it with the "Print" button,
        thanks to which it always agrees with what is on the screen: the scope and
        the language."""
        if not self.sel_gene:
            return
        sym = self.sel_gene.get("symbol", "gen")
        dest = filedialog.asksaveasfilename(
            parent=self, title=tr("Zapisz raport"), defaultextension=".html",
            initialfile=f"{sym}_primers.html", filetypes=[("HTML", "*.html")])
        if not dest:
            return
        try:
            with open(dest, "w", encoding="utf-8") as fh:
                fh.write(report.gene_html(self.sel_gene, link_index=False))
        except OSError as e:
            messagebox.showerror(APP_NAME, f"{tr('Nie udało się zapisać')}: {e}")
            return
        if messagebox.askyesno(APP_NAME, f"{tr('Zapisano')}:\n{dest}\n\n"
                               + L("PDF zrobisz z tego raportu przyciskiem „Drukuj”. "
                                   "Otworzyć teraz?",
                                   "You make a PDF from this report with the “Print” button. "
                                   "Open it now?")):
            env.open_path(dest)

    def show_compat(self):
        """The project report opened on the "Primer compatibility" view (dimers
        between the primers of different genes — a multiplex / a shared master
        mix)."""
        if not self.results:
            messagebox.showinfo(APP_NAME, "Najpierw uruchom projektowanie albo otwórz wyniki.")
            return
        import webbrowser
        mode = self.results[0].get("mode") or "main"
        modes = report.project_modes(self.results_dir) or {mode: self.results}
        dirs = report.project_dirs(self.results_dir) or {mode: self.results_dir}
        root = os.path.normpath(self.results_dir)
        if projects.is_mode_dir(os.path.basename(root)):
            root = os.path.dirname(root)
        path = os.path.join(root, "project_report.html")
        try:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(report.interactive_html(
                    modes, report.project_title(self.results_dir), dirs=dirs,
                    analyses=report.project_analyses(self.results_dir),
                    data=report.project_data(self.results_dir),
                    linked=self._proj_linked()))
        except OSError as e:
            messagebox.showerror(APP_NAME, f"Nie udało się zapisać: {e}")
            return
        webbrowser.open("file:///" + os.path.abspath(path).replace("\\", "/").lstrip("/")
                        + f"#{i18n.LANG}/d/{mode}/compat")

    # ══════════════════════════════════════════════════════════════════════════
    #  THE RESULTS OF THE EXTRA TOOLS: SAVING, LOADING, RECOMPUTING
    # ══════════════════════════════════════════════════════════════════════════
    #: tool -> (gather the input and the settings, put them into the form, compute again)
    #  Every page registers itself here, in its own _page_*.
    def _tool_io(self):
        return getattr(self, "_tool_io_map", {})

    def _tool_register(self, tool, collect, apply_, recompute, label=lambda: ""):
        self._tool_io_map = getattr(self, "_tool_io_map", {})
        self._tool_io_map[tool] = (collect, apply_, recompute, label)

    def _tool_result_set(self, tool, result):
        """The tool remembers its last result — without that there is nothing to
        save."""
        self._tool_results = getattr(self, "_tool_results", {})
        self._tool_results[tool] = result

    def _tool_result(self, tool):
        return (getattr(self, "_tool_results", {}) or {}).get(tool)

    # ── the named sets of the standalone tools ────────────────────────────────
    def _run_name(self, tool):
        """The name of the set typed into the tool card (empty — none yet)."""
        e = (getattr(self, "_run_fields", {}) or {}).get(tool)
        try:
            return (e.get() or "").strip() if e is not None else ""
        except tk.TclError:
            return ""

    def _run_use(self, tool, name):
        e = (getattr(self, "_run_fields", {}) or {}).get(tool)
        try:
            if e is not None:
                e.delete(0, "end")
                e.insert(0, name)
        except tk.TclError:
            pass

    def _run_commit(self, tool):
        """The name the analysis will be saved under.

        An empty field does not block the computation — "paste and compute" is
        meant to stay quick — only the set then gets a name from the date, and it
        is shown in the field at once, so it is clear where the result landed.
        """
        name = self._run_name(tool)
        if not name:
            name = runs.default_name()
            self._run_use(tool, name)
        return name

    def _run_panel(self, parent, tool):
        """The set card — the top part of the right column of a standalone tool.

        Such a tool does not belong to a project, so its analyses have a place of
        their own: results/<tool>/<set name>/. The name is optional, "Previous
        results" allow going back to what has already been computed, and the row
        underneath says plainly where the next computation will land — so that it
        does not have to be guessed or looked for in the folders.
        """
        card = Card(parent, "Zestaw")
        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=18, pady=(10, 6))
        e = ctk.CTkEntry(row, height=32, placeholder_text=tr("nazwa (opcjonalna)"))
        e.pack(side="left", fill="x", expand=True)
        self._run_fields = getattr(self, "_run_fields", {})
        self._run_fields[tool] = e
        for seq in ("<Return>", "<FocusOut>"):
            e.bind(seq, lambda _e=None, t=tool: (self._run_adopt(t),
                                                 self._run_refresh(t)))
        ghost_button(row, "Nowy", lambda t=tool: self._run_new(t), width=76).pack(
            side="left", padx=(8, 0))
        ghost_button(row, "Poprzednie wyniki", lambda t=tool: self._run_open(t),
                     width=150).pack(side="left", padx=(8, 0))
        prow = ctk.CTkFrame(card, fg_color="transparent")
        prow.pack(fill="x", padx=18, pady=(0, 6))
        ctk.CTkLabel(prow, text="Projekt", font=_font(11), text_color=MUTED).pack(
            side="left", padx=(0, 8))
        self._run_projsel = getattr(self, "_run_projsel", {})
        sel = ctk.CTkOptionMenu(prow, values=[self.RUN_NO_PROJECT], height=30,
                                font=_font(12), fg_color=CARD2, button_color=BRAND,
                                button_hover_color=BRAND_H, text_color=INK,
                                dynamic_resizing=False,
                                command=lambda _v=None, t=tool: self._run_link(t))
        scroll_dropdown(sel)
        sel.pack(side="left", fill="x", expand=True)
        self._run_projsel[tool] = sel
        fitwrap(ctk.CTkLabel(
            card, text=L("Projekt jest tu tylko odnośnikiem: analiza zapisuje się w zestawie, "
                         "nie w projekcie — i zostaje, gdy projekt zniknie.",
                         "The project is only a reference here: the analysis is saved in the "
                         "set, not in the project — and stays if the project is gone."),
            font=_font(11), text_color=MUTED, anchor="w", justify="left",
            wraplength=520)).pack(fill="x", padx=18, pady=(0, 2))
        foot = ctk.CTkFrame(card, fg_color="transparent", height=1)
        foot.pack(fill="x", padx=18, pady=(0, 2))
        # one row, without wrapping: a change of the text must not shift the layout of the card
        self._run_notes = getattr(self, "_run_notes", {})
        self._run_notes[tool] = ctk.CTkLabel(foot, text="", font=_font(11),
                                             text_color=MUTED, anchor="w")
        self._run_notes[tool].pack(side="left", fill="x", expand=True)
        # the buttons in a separate row: the third button has nowhere to take space from
        # for the "where it is saved" row, and that one must not wrap
        btns = ctk.CTkFrame(card, fg_color="transparent", height=1)
        btns.pack(fill="x", padx=18, pady=(6, 12))
        ghost_button(btns, "Usuń zestaw", lambda t=tool: self._run_delete(t),
                     width=112).pack(side="right")
        ghost_button(btns, "Raport zestawu ⤓", lambda t=tool: self._run_report(t),
                     width=150).pack(side="right", padx=(0, 8))
        ghost_button(btns, "Dla recenzenta ⤓", lambda t=tool: self._run_audit(t),
                     width=150).pack(side="right", padx=(0, 8))
        return card

    #: the "no project" entry in the selection list in the set card
    RUN_NO_PROJECT = "— bez projektu —"

    def _run_projects(self):
        """Projekty do wyboru w karcie zestawu: nazwa -> odniesienie."""
        out = {}
        for pr in projects.list_projects(self._projects_base()):
            out[pr["name"]] = {"name": pr["name"], "created": pr.get("created", "")}
        return out

    def _run_proj_fill(self, tool):
        """Refreshes the list of projects in the set card, keeping the choice.

        A project may have been created after the page was built, and the one the
        set was pinned to may have been deleted — then it stays on the list with a
        note, because that is still the truth about this analysis.
        """
        sel = (getattr(self, "_run_projsel", {}) or {}).get(tool)
        if sel is None:
            return
        known = self._run_projects()
        ref = (getattr(self, "_run_links", {}) or {}).get(tool) or {}
        values = [self.RUN_NO_PROJECT] + sorted(known)
        want = self.RUN_NO_PROJECT
        if ref.get("name"):
            want = ref["name"]
            if want not in known:
                want = self._run_gone(ref)
                values.append(want)
        try:
            sel.configure(values=values)
            sel.set(want)
        except tk.TclError:
            pass

    @staticmethod
    def _run_gone(ref):
        when = (ref or {}).get("created", "")
        return L(f"{ref.get('name', '')} (projekt usunięty)",
                 f"{ref.get('name', '')} (project deleted)") + (f" · {when}" if when else "")

    def _run_project(self, tool):
        """The project chosen for this set (or an empty dict)."""
        return dict((getattr(self, "_run_links", {}) or {}).get(tool) or {})

    def _run_link(self, tool, ref=None, write=True):
        """Remembers the project choice for the set and — when the set is already on
        the disk — saves it in its description. The project is left untouched."""
        self._run_links = getattr(self, "_run_links", {})
        if ref is None:                       # a choice from the list
            sel = (getattr(self, "_run_projsel", {}) or {}).get(tool)
            try:
                chosen = sel.get() if sel is not None else self.RUN_NO_PROJECT
            except tk.TclError:
                chosen = self.RUN_NO_PROJECT
            known = self._run_projects()
            ref = known.get(chosen, {})       # "without a project" and "(project deleted)" -> {}
        self._run_links[tool] = dict(ref or {})
        name = self._run_name(tool)
        if write and name and os.path.isdir(runs.run_dir(self._projects_base(), tool, name)):
            try:
                runs.set_project(self._projects_base(), tool, name, ref or None)
            except OSError:
                pass
        self._run_proj_fill(tool)
        return self._run_links[tool]

    def _run_where(self, tool):
        """Where the next computation will land — the text of the row under the name
        of the set."""
        name = self._run_name(tool)
        folder = runs.TOOL_DIRS.get(tool, tool)
        if not name:
            return L(f"Zapis: results/{folder}/… — nazwa powstanie z daty.",
                     f"Saved to: results/{folder}/… — the name will come from the date.")
        n = len(runs.analyses(self._projects_base(), tool, name))
        ile = (f"{n} " + report.plural(n, "analiza", "analizy", "analiz")) \
            if i18n.LANG != "en" else (f"{n} " + ("analysis" if n == 1 else "analyses"))
        gdzie = f"results/{folder}/{runs.safe_name(name)}"
        if not n:                       # a fresh set — "0 analyses" adds nothing
            return L(f"Zapis: {gdzie}", f"Saved to: {gdzie}")
        return L(f"Zapis: {gdzie} · {ile}", f"Saved to: {gdzie} · {ile}")

    def _run_strip(self, card, tool):
        """The container for the preview of the set in the results card — the content
        is drawn by _run_strip_render."""
        # height=1: an empty CustomTkinter frame is 200 px by default and would leave
        # a huge hole in the card as long as the set contains nothing
        f = ctk.CTkFrame(card, fg_color="transparent", height=1, corner_radius=0)
        f.pack(fill="x", padx=14, pady=(8, 0))
        self._run_strips = getattr(self, "_run_strips", {})
        self._run_strips[tool] = f
        return f

    def _run_strip_render(self, tool):
        """The analyses of the current set as tiles: a click puts a saved analysis
        back into the form. This is the preview of the tool — in its own card and
        not in a separate window, because most often one comes back to something
        from the same set.
        """
        f = (getattr(self, "_run_strips", {}) or {}).get(tool)
        if f is None or not f.winfo_exists():
            return
        for w in f.winfo_children():
            w.pack_forget()
        f.update_idletasks()
        for w in f.winfo_children():
            w.destroy()
        name = self._run_name(tool)
        items = runs.analyses(self._projects_base(), tool, name) if name else []
        if not items:
            return                       # nothing computed yet — without an empty frame
        ctk.CTkLabel(f, text="W tym zestawie:", font=_font(11), text_color=MUTED).pack(
            side="left", padx=(4, 8))
        from gyracore_primer.assays import results as R
        for a in items[:6]:
            opis = (a.get("label") or a.get("file", ""))[:16]
            godz = self._run_clock(a)
            nv = len(R.version_list(a["path"]))
            if nv:
                godz += f" ·{nv}"            # that many previous versions of this computation
            ctk.CTkButton(f, text=f"{opis} {godz}".strip(), font=_font(11), height=26,
                          corner_radius=8, fg_color=CARD2, hover_color=BRAND_H,
                          text_color=INK, border_width=1, border_color=LINE, width=10,
                          command=lambda p_=a["path"], t=tool: self._run_chip(t, p_)).pack(
                side="left", padx=(0, 6))
        if len(items) > 6:
            ctk.CTkLabel(f, text=f"+{len(items) - 6}", font=_font(11),
                         text_color=MUTED).pack(side="left")

    @staticmethod
    def _run_clock(a):
        """The time of the analysis for the tile — with seconds, because two analyses
        from the same minute would look identical."""
        m = re.search(r"-(\d{6})\.gcres\.json$", a.get("file", "") or "")
        if m:
            t = m.group(1)
            return f"{t[:2]}:{t[2:4]}:{t[4:]}"
        return (a.get("saved") or "")[11:16]

    def _run_chip(self, tool, path):
        """A clicked analysis from the preview of the set goes back into the form."""
        from gyracore_primer.assays import results as R
        try:
            saved = R.load(path, tool)
        except (OSError, ValueError) as e:
            messagebox.showerror(APP_NAME, f"{tr('Nie udało się wczytać')}: {e}")
            return
        self._tool_use_env(tool, saved)

    def _run_adopt(self, tool):
        """Takes over the link from the chosen set (after "Append here"/"Load")."""
        name = self._run_name(tool)
        ref = runs.project_of(self._projects_base(), tool, name) if name else {}
        self._run_link(tool, ref=ref, write=False)

    def _run_refresh(self, tool, covered=True):
        """Refreshes what the set card says: the "where it is saved" row, the list of
        projects and the preview."""
        def fn():
            lbl = (getattr(self, "_run_notes", {}) or {}).get(tool)
            try:
                if lbl is not None:
                    lbl.configure(text=self._run_where(tool))
            except tk.TclError:
                pass
            self._run_proj_fill(tool)
            if tool in self.DATA_TOOLS:
                self._tool_data_refresh(tool)
            self._run_strip_render(tool)
        if covered:
            self._covered_ui(fn, page=tool)
        else:
            fn()

    def _run_report(self, tool):
        """The HTML report of the set — beside its analyses; the PDF is made from it
        by printing.

        A set does not belong to a project, so it has a report of its own. It is
        saved in the folder of the set, so that it lies where the results it is
        about are.
        """
        name = self._run_name(tool)
        if not name:
            self._tool_msg(tool, L("Najpierw policz coś albo wskaż zestaw "
                                   "— „Poprzednie wyniki”.",
                                   "Compute something first, or pick a set "
                                   "— “Previous results”."), ok=False)
            return
        folder = runs.run_dir(self._projects_base(), tool, name)
        try:
            path = report.run_report(folder, tool, name, self._run_project(tool),
                                     runs.data_of(self._projects_base(), tool, name))
        except ValueError:
            self._tool_msg(tool, L("Ten zestaw nie ma jeszcze żadnej analizy.",
                                   "This set has no analysis yet."), ok=False)
            return
        except OSError as e:
            messagebox.showerror(APP_NAME, f"{tr('Nie udało się zapisać')}: {e}")
            return
        self._tool_msg(tool, tr("Zapisano") + f": {path}")
        if messagebox.askyesno(APP_NAME, f"{tr('Zapisano')}:\n{path}\n\n"
                               + L("PDF zrobisz z tego raportu przyciskiem „Drukuj”. "
                                   "Otworzyć teraz?",
                                   "You make a PDF from this report with the “Print” "
                                   "button. Open it now?")):
            env.open_path(path)

    def _how_it_works(self):
        """Documentation: a description of the whole program, without running the
        tools.

        The reviewer pack (`_run_audit`) describes ONE computed analysis. This is
        something else: reading what the program does before anything is
        computed — and not only for the purposes of a review. The description is
        put together from the program itself (the methodology steps, the
        thresholds from the constants, the code through `inspect`, the full
        citations), so it cannot drift apart from the code. The file is created in
        the user data folder, because the program folder in the installer version
        is read-only.
        """
        ready = self._handbook_ready()
        if ready:
            self._handbook = ready
            self._handbook_note(ready)
            env.open_path(ready)
            return
        path = os.path.join(HOME, "docs", report.HANDBOOK_FILE)

        def build():
            try:
                made = report.write_handbook(os.path.dirname(path))
            except OSError as e:
                messagebox.showerror(APP_NAME, f"{tr('Nie udało się zapisać')}: {e}",
                                     parent=self)
                return
            self._handbook = made
            self._handbook_note(made)
            env.open_path(made)

        self._covered_ui(build, page="about")

    @staticmethod
    def _handbook_ready():
        """The documentation ready for THIS version, or "".

        The description is the same for everyone who has this version — it comes
        out of the program's own code — so the package carries it built
        (packaging/gyracore_primer.spec writes it at build time) and the button
        only opens it. The version in the file has to match the program: a copy
        from git has the same folder for the program's files and for what it
        creates, so yesterday's file must not be passed off as today's.
        """
        for folder in (os.path.join(HERE, "docs"), os.path.join(HOME, "docs")):
            path = os.path.join(folder, report.HANDBOOK_FILE)
            try:
                with open(path, encoding="utf-8") as fh:
                    head = fh.read(4096)
            except OSError:
                continue
            if f"{APP_NAME} {APP_VERSION}" in head:
                return path
        return ""

    def _handbook_note(self, path):
        """Where the documentation is - under the button, instead of a dialog that
        would have to be clicked away before anything opened.

        It says "the file" and not "saved", because in an installed copy it was
        not saved by anyone here: it came with the program.
        """
        try:
            self.doc_msg.configure(text=f"{tr('Plik')}: {path}")
            if not self.doc_msg.winfo_manager():
                self.doc_msg.pack(fill="x", padx=24, pady=(0, 10))
        except (AttributeError, tk.TclError):
            pass

    def _run_audit(self, tool):
        """The reviewer pack: what this set was computed with.

        Reviewers sometimes ask not for the result but for the computation — the
        fragment of the code, the call with the parameters used and the
        methodological basis. The pack puts that together from the program itself
        (the code read through `inspect`, the thresholds from the module
        constants, the parameters from the saved analyses), so it cannot drift
        apart from what really computed the result. The PDF is made from it by
        printing, as with the report.
        """
        name = self._run_name(tool)
        if not name:
            self._tool_msg(tool, L("Najpierw policz coś albo wskaż zestaw "
                                   "— „Poprzednie wyniki”.",
                                   "Compute something first, or pick a set "
                                   "— “Previous results”."), ok=False)
            return
        folder = runs.run_dir(self._projects_base(), tool, name)
        try:
            path = report.audit_report(folder, tool, name, self._run_project(tool),
                                       runs.data_of(self._projects_base(), tool, name))
        except ValueError:
            self._tool_msg(tool, L("Ten zestaw nie ma jeszcze żadnej analizy.",
                                   "This set has no analysis yet."), ok=False)
            return
        except OSError as e:
            messagebox.showerror(APP_NAME, f"{tr('Nie udało się zapisać')}: {e}")
            return
        self._tool_msg(tool, tr("Zapisano") + f": {path}")
        if messagebox.askyesno(APP_NAME, f"{tr('Zapisano')}:\n{path}\n\n"
                               + L("Paczka ma kod, który policzył wynik, wywołania z "
                                   "użytymi parametrami, progi i źródła. PDF zrobisz z "
                                   "niej przyciskiem „Drukuj”. Otworzyć teraz?",
                                   "The pack holds the code that computed the result, the "
                                   "calls with the parameters used, the thresholds and the "
                                   "references. You make a PDF from it with the “Print” "
                                   "button. Open it now?")):
            env.open_path(path)

    def _run_delete(self, tool):
        """Deleting a whole set from the tool card — when it is no longer needed."""
        name = self._run_name(tool)
        if not name:
            self._tool_msg(tool, L("Najpierw wskaż zestaw — „Poprzednie wyniki”.",
                                   "Pick a set first — “Previous results”."), ok=False)
            return
        path = runs.run_dir(self._projects_base(), tool, name)
        if not os.path.isdir(path):
            self._tool_msg(tool, L("Tego zestawu nie ma jeszcze na dysku.",
                                   "This set is not on disk yet."), ok=False)
            return
        if not messagebox.askyesno(APP_NAME, tr("Usunąć zestaw") + f" „{name}”? "
                                   + tr("Zapisane w nim analizy przepadną.")):
            return
        left = runs.delete_run(path)
        if left:
            messagebox.showwarning(APP_NAME, tr("Nie udało się usunąć wszystkiego: ")
                                   + os.path.basename(left[0]))
        self._run_use(tool, "")
        (getattr(self, "_tool_loaded", {}) or {}).pop(tool, None)
        self._run_link(tool, ref={}, write=False)
        self._run_refresh(tool)
        self._tool_msg(tool, L("Zestaw usunięty. Kolejna analiza założy nowy.",
                               "The set has been deleted. The next analysis starts a new one."))

    def _run_new(self, tool):
        """The next analysis is to go into a new set, not to be appended to the old
        one."""
        self._run_use(tool, "")
        (getattr(self, "_tool_loaded", {}) or {}).pop(tool, None)
        self._run_refresh(tool)
        self._tool_msg(tool, L("Nowy zestaw — nadaj mu nazwę albo zostaw puste pole "
                               "(program nazwie go datą). Kolejna analiza zapisze się "
                               "osobno od poprzednich.",
                               "A new set — give it a name or leave the field empty "
                               "(the program names it by date). The next analysis is "
                               "saved separately from the previous ones."))

    def _run_open(self, tool):
        """The previous results of this tool: loading an analysis or choosing a
        set."""
        from gyracore_primer.assays import results as R
        heading = dict(self.NAV_ITEMS).get(tool, tool)
        dlg = RunOpenDialog(self, self._projects_base(), tool, heading)
        self.wait_window(dlg)
        res = getattr(dlg, "result", None)
        if not res:
            return
        if res[0] == "pick":
            self._run_use(tool, res[1])
            self._run_adopt(tool)
            self._run_refresh(tool)
            self._tool_msg(tool, L("Kolejne analizy dopiszą się do zestawu ",
                                   "Further analyses are appended to set ")
                           + f"„{res[1]}”.")
            return
        _what, path, name = res
        try:
            saved = R.load(path, tool)
        except (OSError, ValueError) as e:
            messagebox.showerror(APP_NAME, f"{tr('Nie udało się wczytać')}: {e}")
            return
        self._run_use(tool, name)
        self._run_adopt(tool)
        self._run_refresh(tool)
        self._tool_use_env(tool, saved)

    def _tool_dir(self, tool=""):
        """The analyses folder: a named set of a standalone tool, or the tool's folder
        in the current project (created at the first save)."""
        if tool in runs.STANDALONE:
            name = self._run_name(tool)
            return runs.run_dir(self._projects_base(), tool, name) if name \
                else runs.tool_dir(self._projects_base(), tool)
        if not self.project_open():
            return ""
        return projects.tools_dir(self.project_path, tool)

    def _tool_autosave(self, tool, result):
        """A computed result goes into the project at once.

        A separate "Save result" button only multiplied the steps: all the results
        belong to the project anyway and are looked at in "Results and preview".
        Repeating the same computation with the same input overwrites the previous
        save, so that clicking round and round does not leave dozens of identical
        files behind — while computing something else starts a new analysis.
        """
        from gyracore_primer.assays import results as R
        own = tool in runs.STANDALONE          # a standalone tool: a set of its own
        if not result or (not own and not self.project_open()):
            return
        collect, _apply, _re, label = self._tool_io().get(tool, (None, None, None, None))
        if collect is None:
            return
        try:
            inp, settings = collect()
            env_ = R.envelope(tool, inp, settings, result, refs=self._tool_refs(tool),
                              label=(label() if label else ""),
                              project=(self._run_project(tool) if own else None),
                              data=(self._tool_data(tool) if tool in self.DATA_TOOLS
                                    else None))
            if own:
                name_ = self._run_commit(tool)
                folder = runs.create(self._projects_base(), tool, name_)
                runs.set_project(self._projects_base(), tool, name_,
                                 self._run_project(tool) or None)
                if tool in self.DATA_TOOLS:
                    runs.set_data(self._projects_base(), tool, name_, env_.get("data"))
            else:
                folder = self._tool_dir(tool)
            os.makedirs(folder, exist_ok=True)
            path = R.same_input_path(folder, env_)
            if path:
                # the same computation once more: the previous result is set aside,
                # only if the new one differs from it
                try:
                    with open(path, encoding="utf-8") as fh:
                        R.keep_version(path, json.load(fh), env_)
                except (OSError, ValueError):
                    pass
            else:
                path = R.unique_path(folder, R.suggest_name(tool, env_["label"]))
            R.save(env_, path)
            if not own:
                projects.touch(self.project_path, tool)
        except (OSError, ValueError, tk.TclError):
            return                      # the save must not get in the way of showing the result
        if not own:
            self._covered_ui(self._proj_strip_render, page="results")

    def _tool_use_env(self, tool, saved):
        """Puts a saved analysis into the tool's form and remembers it for the
        comparison."""
        _collect, apply_, _re, _lab = self._tool_io().get(tool, (None, None, None, None))
        if apply_ is None:
            return
        self._covered(lambda: (apply_(saved.get("input") or {}, saved.get("settings") or {}),
                               self._data_line_refresh(tool)))
        self._tool_loaded = getattr(self, "_tool_loaded", {})
        self._tool_loaded[tool] = saved
        self._tool_result_set(tool, saved.get("result"))
        when, prog = saved.get("saved", "?"), saved.get("program", "?")
        self._tool_msg(tool, tr("Wczytano wynik z ") + f"{when} ({prog}). "
                       + tr("„Przelicz ponownie” sprawdzi, czy wychodzi to samo."), ok=True)

    def tool_recompute(self, tool):
        """Computes afresh and compares with the loaded result."""
        env = (getattr(self, "_tool_loaded", {}) or {}).get(tool)
        if not env:
            messagebox.showinfo(APP_NAME, tr("Najpierw wczytaj zapisany wynik."))
            return
        _c, _a, recompute, _l = self._tool_io().get(tool, (None, None, None, None))
        if recompute is None:
            return
        self._tool_pending_cmp = tool            # the comparison once the result comes back from the thread
        recompute()

    def _tool_show(self, tool, page, render, result):
        """Remembers the result, saves it in the project, draws it and — when this was
        a recomputation — compares it with the loaded analysis.

        The order matters: the cover defers the drawing, so a comparison made
        earlier would disappear under the description of the fresh result.
        """
        self._tool_result_set(tool, result)
        self._tool_autosave(tool, result)

        def fn():
            render()
            if tool in runs.STANDALONE:
                self._run_refresh(tool, covered=False)   # under the same cover as the drawing
            self._tool_after_recompute(tool, result)
        self._covered_ui(fn, page=page)

    def _tool_cancel_cmp(self):
        """The computation failed — the next, unrelated result is not to be compared
        with the loaded analysis."""
        self._tool_pending_cmp = None

    def _tool_after_recompute(self, tool, result):
        """Called when a recomputed result has come back from the computation
        thread."""
        from gyracore_primer.assays import results as R
        env = (getattr(self, "_tool_loaded", {}) or {}).get(tool)
        if not env or getattr(self, "_tool_pending_cmp", None) != tool:
            return
        self._tool_pending_cmp = None
        cmp_ = R.compare(env, result)
        self._tool_msg(tool, R.summary(cmp_, en=(i18n.LANG == "en")), ok=cmp_["same"])
        if not cmp_["same"]:
            txt = (R.summary(cmp_, en=(i18n.LANG == "en")) + "\n\n"
                   + "\n".join(cmp_["diff"][:12]))
            self.after(0, lambda: messagebox.showwarning(APP_NAME, txt))

    def _tool_refs(self, tool):
        """The source entries a given tool rests on."""
        mods = {"cloning": "cloning", "sanger": "sanger", "snp": "snp",
                "methyl": "methyl", "dpcr": "dpcr"}
        if tool in mods:
            try:
                mod = __import__(f"gyracore_primer.assays.{mods[tool]}", fromlist=["REFERENCES"])
                return list(getattr(mod, "REFERENCES", []))
            except Exception:                                # noqa: BLE001
                return []
        from gyracore_primer import methods as _m
        return [(t, r) for t, r in _m.REFERENCES if t in ("[3]", "[4]", "[7]", "[11]")]

    #: the name of a tool -> the prefix of its widgets (where they differ)
    TOOL_PREFIX = {"cloning": "clon", "methyl": "meth", "sanger": "clon"}

    #: "dpcr_bio" is a separate dPCR button (the choice of the enzyme), which needs biopython
    TOOL_BTN_NEEDS = {"dpcr_bio": "cloning"}
    #: the field in which a tool's page keeps "I am computing right now"
    TOOL_BUSY_FLAG = {"oligo": "_oligo_busy", "cloning": "_clon_busy",
                      "snp": "_snp_busy", "methyl": "_meth_busy"}

    def _tool_right(self, parent, tool, title="Wyniki", console=True):
        """The right column of a standalone tool, divided into three parts:

            Set               — where this will land and what is already in it,
            Analysis          — the message, "> ..." and "Stop",
            Results           — the preview of the set and the result of the last
                                computation.

        Returns (the console card, the results card). With `console=False` the
        console is not created (dPCR computes with three separate buttons by its
        own cards) and both names point to the results card.
        """
        right = ctk.CTkFrame(parent, fg_color="transparent")
        right.grid(row=1, column=1, sticky="nsew")
        right.grid_columnconfigure(0, weight=1)
        right.grid_rowconfigure(2, weight=1)
        self._run_panel(right, tool).grid(row=0, column=0, sticky="ew", pady=(0, 10))
        cons = None
        if console:
            cons = Card(right, "Analiza")
            cons.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        res = Card(right, title)
        res.grid(row=2, column=0, sticky="nsew")
        self._run_strip(res, tool)
        self._run_refresh(tool, covered=False)     # the "where it is saved" row visible at once
        return (cons or res), res

    #: the tools whose result depends on the reference data — and only in the input
    #: mode that uses them (nothing depends on them with a pasted sequence)
    DATA_TOOLS = ("cloning", "snp")

    def _data_source_line(self, tool):
        """What this tool will compute on with the current input: (the text, whether
        it is fine).

        The result depends on the **input mode**, not on the tool itself: cloning
        from a pasted ORF and SNP from a pasted sequence do not touch any
        reference data, so speaking of an organism and a release there would be
        misleading.
        """
        prof = self._tool_org(tool) if tool in self.DATA_TOOLS else self._org()
        org = (prof or {}).get("name", "")
        ver = organisms.data_release(prof)
        paths = self._tool_paths(tool) if tool in self.DATA_TOOLS else {}
        if tool == "cloning":
            gene = self.clon_gene.get().strip()
            seq = self.clon_seq.get("1.0", "end").strip()
            if seq and not gene:
                return L("Liczę z wklejonej sekwencji — dane referencyjne niepotrzebne.",
                         "Computing from the pasted sequence — no reference data needed."), True
            if not gene:
                return "", True
            idx = paths.get("local_index") or ""
            if not idx:
                return L("Brak lokalnej bazy sekwencji — symbol genu wymaga danych "
                         "ze strony „Dane i bazy”.",
                         "No local sequence database — a gene symbol needs data from the "
                         "“Data and databases” page."), False
            gdzie = f"{org}" + (f" · {ver}" if ver else "")
            return L(f"Liczę na danych: {gdzie}", f"Computing on data: {gdzie}"), True
        if tool == "snp":
            rs = self.snp_rs.get().strip()
            seq = self.snp_seq.get("1.0", "end").strip()
            if seq and not rs:
                return L("Liczę z wklejonej sekwencji — dane referencyjne niepotrzebne.",
                         "Computing from the pasted sequence — no reference data needed."), True
            if not rs:
                return "", True
            gdb = paths.get("genome_db") or ""
            if gdb:
                return L(f"Liczę na danych: {org} · lokalna baza genomu "
                         f"({os.path.basename(gdb)})",
                         f"Computing on data: {org} · local genome database "
                         f"({os.path.basename(gdb)})"), True
            return L(f"Allele z Ensembl, sekwencja wokół wariantu też z Ensembl "
                     f"({org}) — potrzebny internet; lokalna baza genomu liczyłaby bez sieci.",
                     f"Alleles from Ensembl and the sequence around the variant from Ensembl "
                     f"({org}) — internet needed; a local genome database would work "
                     f"offline."), True
        return "", True

    def _data_line_refresh(self, tool):
        """Refreshes the "Computing on: ..." row (the text alone — the layout does not
        change)."""
        lbl = (getattr(self, "_data_lines", {}) or {}).get(tool)
        if lbl is None:
            return
        text, ok = self._data_source_line(tool)
        try:
            lbl.configure(text=text, text_color=(MUTED if ok else BAD))
        except tk.TclError:
            pass

    def _data_line(self, parent, tool):
        """The row under the message in the "Analysis" card: what this will be
        computed on.

        One row, without wrapping: a change of the text must not shift the layout
        of the card.
        """
        self._data_lines = getattr(self, "_data_lines", {})
        lbl = ctk.CTkLabel(parent, text="", font=_font(11), text_color=MUTED, anchor="w")
        lbl.pack(fill="x", padx=18, pady=(0, 6))
        self._data_lines[tool] = lbl
        self._data_line_refresh(tool)
        return lbl

    # ── the data chosen for a single tool ─────────────────────────────────────
    def _tool_locked(self, tool):
        """The data imposed by the project the set is linked with (or {}).

        A set linked with a project computes on the project's data — otherwise one
        project would end up holding results from different releases, with no
        trace. The lock can be lifted knowingly ("Change anyway"), and then the
        program says what will drift apart.
        """
        if (getattr(self, "_tool_unlock", {}) or {}).get(tool):
            return {}
        ref = self._run_project(tool)
        if not ref.get("name"):
            return {}
        try:
            path = projects.project_dir(self._projects_base(), ref["name"])
        except ValueError:
            return {}
        try:
            if not runs.same_project(projects.load(path) or {}, ref):
                return {}
            saved = projects.data_of(path)
        except OSError:
            return {}
        return saved if saved.get("organism") else {}

    def _tool_org(self, tool):
        """The organism this tool will compute on."""
        lock = self._tool_locked(tool)
        if lock.get("org"):
            return dict(lock["org"])
        slug = (getattr(self, "_tool_orgs", {}) or {}).get(tool, "")
        if slug:
            for prof in self._pdata_orgs().values():
                if prof.get("slug") == slug:
                    return prof
        sp = self._tool_species(tool)
        if sp:                      # narrowed down to a species: its first downloaded release
            first = next(iter(self._pdata_orgs(sp).values()), None)
            if first is not None:
                return first
        return self._org()

    def _tool_paths(self, tool):
        """The data files of the chosen organism.

        For the organism set in the program — the paths from the settings; for
        another one — its remembered paths, and when there are none, what lies in
        its folder. The choice in the tool changes nothing in the program.
        """
        lock = self._tool_locked(tool)
        if lock.get("organism"):
            return {"local_folder": lock.get("folder", ""), "local_index": lock.get("index", ""),
                    "blast_db": lock.get("blast_db", ""), "genome_db": lock.get("genome_db", "")}
        prof = self._tool_org(tool)
        if self._org_key(prof) == self._org_key():
            return {k: self.cfg.get(k, "") for k in self.PATH_KEYS}
        p = dict((self.cfg.get("org_paths") or {}).get(self._org_key(prof)) or {})
        folder = p.get("local_folder") or self._version_folder(prof)
        found = datasets.scan_folder(folder) if folder and os.path.isdir(folder) else {}
        p["local_folder"] = folder
        p["local_index"] = p.get("local_index") or found.get("index") or ""
        p["blast_db"] = p.get("blast_db") or found.get("rna_db") or ""
        p["genome_db"] = p.get("genome_db") or found.get("genome_db") or ""
        return p

    def _tool_data(self, tool):
        """A description of the data used by the tool — saved with the result."""
        lock = self._tool_locked(tool)
        if lock.get("organism"):
            return dict(lock)
        prof = self._tool_org(tool)
        return projects.data_binding(prof, dict(self.cfg, **self._tool_paths(tool)),
                                     organisms.data_version(prof))

    def _data_missing_text(self, tool=""):
        """What exactly is needed and what is missing — instead of a general
        "missing"."""
        czego = {"cloning": L("indeksu sekwencji", "a sequence index"),
                 "snp": L("bazy genomu", "a genome database")}.get(
                     tool, L("danych organizmu", "organism data"))
        return L(f"Nie ma pobranych żadnych danych — do tej analizy potrzeba {czego}. "
                 "Pobierz organizm w „Danych i bazach”.",
                 f"No data has been downloaded — this analysis needs {czego}. "
                 "Download an organism in “Data and databases”.")

    def _tool_data_card(self, parent, tool):
        """The "Data for this analysis" card in the tool settings.

        It is only in the tools whose result depends on the data (cloning, SNP) —
        and there too not in every input mode: nothing depends on them with a
        pasted sequence.
        """
        c = Card(parent, "Dane do tej analizy",
                 "Organizm z biblioteki programu. Wybór dotyczy tylko tego narzędzia "
                 "— niczego w programie nie przestawia.")
        c.pack(fill="x", pady=(0, 12))
        self._tool_sp_sel = getattr(self, "_tool_sp_sel", {})
        self._tool_org_sel = getattr(self, "_tool_org_sel", {})
        # the organism narrows the list of releases; without it all the downloaded ones are visible
        sp = scroll_dropdown(ctk.CTkOptionMenu(
            c, values=self._species_values(), height=32, font=_font(12), fg_color=CARD2,
            button_color=BRAND, button_hover_color=BRAND_H, text_color=INK,
            dynamic_resizing=False,
            command=lambda _v=None, t=tool: self._tool_sp_pick(t)))
        sp.pack(fill="x", padx=18, pady=(12, 6))
        self._tool_sp_sel[tool] = sp
        sel = scroll_dropdown(ctk.CTkOptionMenu(
            c, values=[tr(self.NO_DATA)], height=32, font=_font(12),
            fg_color=CARD2, button_color=BRAND, button_hover_color=BRAND_H, text_color=INK,
            dynamic_resizing=False,
            command=lambda _v=None, t=tool: self._tool_org_pick(t)))
        sel.pack(fill="x", padx=18, pady=(0, 6))
        self._tool_org_sel[tool] = sel
        self._tool_data_msgs = getattr(self, "_tool_data_msgs", {})
        self._tool_data_msgs[tool] = fitwrap(ctk.CTkLabel(
            c, text="", font=_font(11), text_color=MUTED, anchor="w", justify="left",
            wraplength=380))
        self._tool_data_msgs[tool].pack(fill="x", padx=18, pady=(0, 6))
        row = ctk.CTkFrame(c, fg_color="transparent")
        row.pack(fill="x", padx=18, pady=(0, 14))
        self._tool_data_btns = getattr(self, "_tool_data_btns", {})
        self._tool_data_btns[tool] = ghost_button(
            row, "Otwórz „Dane i bazy”", lambda: self.show("data"), width=170)
        self._tool_data_btns[tool].pack(side="left")
        self._tool_unlock_btns = getattr(self, "_tool_unlock_btns", {})
        self._tool_unlock_btns[tool] = ghost_button(
            row, "Zmień mimo to", lambda t=tool: self._tool_data_unlock(t), width=130)
        self._tool_data_refresh(tool)
        return c

    def _tool_species(self, tool):
        """The species the list of releases has been narrowed to in this tool ("" =
        all)."""
        sel = (getattr(self, "_tool_sp_sel", {}) or {}).get(tool)
        try:
            return self._species_pick(sel.get())[0] if sel is not None else ""
        except tk.TclError:
            return ""

    def _tool_species_name(self, tool):
        """The name of the organism chosen in the card — also when nothing has been
        downloaded for it."""
        sel = (getattr(self, "_tool_sp_sel", {}) or {}).get(tool)
        try:
            return self._species_pick(sel.get())[1] if sel is not None else ""
        except tk.TclError:
            return ""

    def _tool_sp_pick(self, tool):
        """An organism has been chosen — we take the release from its downloaded
        ones."""
        sel = (getattr(self, "_tool_sp_sel", {}) or {}).get(tool)
        try:                                 # a group header is not a choice
            if (sel.get() or "").strip().startswith("──"):
                sel.set(tr(self.ANY_SPECIES))
        except (AttributeError, tk.TclError):
            pass
        self._tool_orgs = getattr(self, "_tool_orgs", {})
        self._tool_orgs[tool] = ""          # the release will be chosen from the new, shorter list
        self._tool_data_refresh(tool)

    def _tool_org_pick(self, tool):
        """A release has been chosen for this tool."""
        prof = self._pdata_orgs(self._tool_species(tool)).get(self._tool_org_sel[tool].get())
        self._tool_orgs = getattr(self, "_tool_orgs", {})
        self._tool_orgs[tool] = (prof or {}).get("slug", "")
        self._tool_data_refresh(tool)

    def _tool_data_unlock(self, tool):
        """A knowing departure from the project's data."""
        self._tool_unlock = getattr(self, "_tool_unlock", {})
        self._tool_unlock[tool] = True
        self._tool_data_refresh(tool)
        self._tool_msg(tool, L("Dane odblokowane. Wynik policzony na innych danych niż "
                               "projekt nie będzie z nim wprost porównywalny — zapisze się "
                               "to przy analizie.",
                               "Data unlocked. A result computed on data other than the "
                               "project’s will not be directly comparable with it — "
                               "this is recorded with the analysis."), ok=False)

    def _alert_button(self, btn, on):
        """The button in red (something needs doing) or an ordinary one."""
        try:
            btn.configure(border_color=(ALERT_LINE if on else LINE),
                          text_color=("#FF9DBC" if on else INK),
                          hover_color=(ALERT if on else CARD2),
                          font=_font(12, "bold" if on else "normal"))
        except tk.TclError:
            pass

    def _tool_data_refresh(self, tool):
        """Refreshes the tool's data card (the lists, the lock, the description) and
        the "Computing on" row."""
        sel = (getattr(self, "_tool_org_sel", {}) or {}).get(tool)
        if sel is None:
            return
        lock = self._tool_locked(tool)
        species = self._data_species()
        sp_sel = (getattr(self, "_tool_sp_sel", {}) or {}).get(tool)
        sp_key = self._tool_species(tool)
        orgs = self._pdata_orgs(sp_key)
        prof = self._tool_org(tool)
        msg = (getattr(self, "_tool_data_msgs", {}) or {}).get(tool)
        btn_data = (getattr(self, "_tool_data_btns", {}) or {}).get(tool)
        wanted = self._tool_species_name(tool)
        # a chosen organism with no downloaded data: we do not pretend that we have anything
        if wanted and not sp_key and not lock:
            try:
                sel.configure(values=[tr(self.NO_DATA)], state="disabled")
                sel.set(tr(self.NO_DATA))
                sp_sel.configure(values=self._species_values(), state="normal")
            except (AttributeError, tk.TclError):
                pass
            if msg is not None:
                msg.configure(text=L(f"Dla organizmu {wanted} nie ma jeszcze pobranych "
                                     "danych — pobierz je w „Danych i bazach”.",
                                     f"No data has been downloaded for {wanted} yet — "
                                     "download it in “Data and databases”."), text_color=BAD)
            if btn_data is not None:
                self._alert_button(btn_data, True)
            unlock = (getattr(self, "_tool_unlock_btns", {}) or {}).get(tool)
            if unlock is not None:
                unlock.pack_forget()
            self._data_line_refresh(tool)
            return
        # the library is empty: we show no release, because there is none
        if not species and not lock:
            try:                      # the organism can always be chosen, the release is not there
                sp_sel.configure(values=self._species_values(), state="normal")
                sel.configure(values=[tr(self.NO_DATA)], state="disabled")
                sel.set(tr(self.NO_DATA))
            except (AttributeError, tk.TclError):
                pass
            if msg is not None:
                msg.configure(text=self._data_missing_text(tool), text_color=BAD)
            if btn_data is not None:
                self._alert_button(btn_data, True)
            unlock = (getattr(self, "_tool_unlock_btns", {}) or {}).get(tool)
            if unlock is not None:
                unlock.pack_forget()
            self._data_line_refresh(tool)
            return
        if btn_data is not None:
            self._alert_button(btn_data, False)
        try:
            sp_sel.configure(values=self._species_values(),
                             state=("disabled" if lock else "normal"))
            if lock or sp_key:
                sp_sel.set(next((v for v in self._species_values()
                                 if v.split(" — ")[0].strip().lower()
                                 == (prof.get("name", "") or "").lower()),
                                tr(self.ANY_SPECIES)))
            elif not wanted:
                sp_sel.set(tr(self.ANY_SPECIES))
        except (AttributeError, tk.TclError):
            pass
        values = list(orgs) or [tr(self.NO_DATA)]
        want = self._pdata_label(prof, sp_key) or (f"{prof.get('name', '')} · "
                                                   f"{organisms.data_release(prof)}")
        if want not in values:
            values = [want] + values
        try:
            sel.configure(values=values, state=("disabled" if lock else "normal"))
            sel.set(want)
        except tk.TclError:
            pass
        btn = (getattr(self, "_tool_unlock_btns", {}) or {}).get(tool)
        if lock:
            if btn is not None:
                btn.pack(side="left", padx=(8, 0))
            if msg is not None:
                msg.configure(text=L("Uzupełniono zgodnie z projektem „"
                                     + self._run_project(tool).get("name", "") + "”. "
                                     "Zmiana może dać wynik nieporównywalny z resztą projektu.",
                                     "Filled in from project “"
                                     + self._run_project(tool).get("name", "") + "”. "
                                     "A change may give a result not comparable with the "
                                     "rest of the project."), text_color=WARN)
        else:
            if btn is not None:
                btn.pack_forget()
            if msg is not None:
                stan = self._version_state(prof)[0] if prof else "none"
                msg.configure(
                    text={"complete": L("Dane tego wydania są kompletne.",
                                        "This release is complete."),
                          "partial": L("Dane tego wydania są niepełne — uzupełnij je "
                                       "w „Danych i bazach”.",
                                       "This release is incomplete — complete it in "
                                       "“Data and databases”."),
                          "none": L("Tego wydania nie ma na dysku — pobierz je "
                                    "w „Danych i bazach”.",
                                    "This release is not on disk — download it in "
                                    "“Data and databases”.")}[stan],
                    text_color=(MUTED if stan == "complete" else WARN))
        self._data_line_refresh(tool)

    def _tool_actions(self, parent, tool, label, run_fn):
        """Controlling the computation in the result card — just as with primer
        design.

        The button computes according to the settings in the left column, and
        "Stop" allows a long analysis (finding the gene, BLAST) to be abandoned
        and started again without waiting.
        """
        btn = self._tool_btn(tool, primary_button(parent, "▶  " + label, run_fn, height=42))
        btn.configure(font=_font(14, "bold"))
        btn.pack(fill="x", padx=18, pady=(2, 6))
        stop = ghost_button(parent, "Przerwij", lambda t=tool: self._tool_cancel(t),
                            state="disabled")
        stop.pack(fill="x", padx=18, pady=(0, 10))
        self._tool_stop = getattr(self, "_tool_stop", {})
        self._tool_stop[tool] = stop
        return btn

    def _tool_started(self, tool):
        """The start of a computation: the button inactive, "Stop" active.

        Returns the number of this computation — the result of an older number (an
        abandoned one) will be skipped, so that it does not replace the result of
        a newer one.
        """
        self._tool_gen = getattr(self, "_tool_gen", {})
        self._tool_gen[tool] = gen = self._tool_gen.get(tool, 0) + 1
        self._tool_running(tool, True)
        return gen

    def _tool_live(self, tool, gen) -> bool:
        """Whether this computation is still the one the window is waiting for (called
        from a thread)."""
        return (getattr(self, "_tool_gen", {}) or {}).get(tool) == gen

    def _tool_running(self, tool, busy):
        for b in (getattr(self, "_tool_btns", {}) or {}).get(tool, []):
            try:
                b.configure(state="disabled" if busy else "normal")
            except tk.TclError:
                pass
        stop = (getattr(self, "_tool_stop", {}) or {}).get(tool)
        try:
            if stop is not None:
                stop.configure(state="normal" if busy else "disabled")
        except tk.TclError:
            pass
        if not busy:
            self.refresh_tool_gates()      # a missing library disables the button again

    def _tool_cancel(self, tool):
        """Abandoning a computation: the window stops waiting for it and it can be
        started again.

        The computation itself comes to an end in the background (it leaves no
        files or changes behind), but its result is skipped — the program does not
        pretend to kill the computation.
        """
        self._tool_gen = getattr(self, "_tool_gen", {})
        self._tool_gen[tool] = self._tool_gen.get(tool, 0) + 1
        setattr(self, self.TOOL_BUSY_FLAG.get(tool, "_none_busy"), False)
        self._tool_running(tool, False)
        self._tool_msg(tool, L("Przerwano. Zmień, co trzeba, i policz jeszcze raz.",
                               "Stopped. Change what you need and compute again."), ok=False)

    def _tool_btn(self, tool, button):
        """Remembers the tool's compute button, so that it can be disabled when a
        library is missing for that very tool."""
        self._tool_btns = getattr(self, "_tool_btns", {})
        self._tool_btns.setdefault(tool, []).append(button)
        return button

    def refresh_tool_gates(self):
        """Blocks the computation in the tools that are missing something — each one
        separately.

        There is no preview mode for the whole program any more: a project can
        always be created and looked at, and a missing library disables only the
        tool that needs it (dPCR is computed by Python alone, so it always
        works).
        """
        for tool, buttons in (getattr(self, "_tool_btns", None) or {}).items():
            miss = env.tool_missing(self.TOOL_BTN_NEEDS.get(tool, tool), self.cfg)
            for b in buttons:
                try:
                    b.configure(state="disabled" if miss else "normal",
                                fg_color=("#D9D2EA", "#352B55") if miss else BRAND)
                except tk.TclError:
                    pass
            if miss:
                self._tool_msg(self.TOOL_BTN_NEEDS.get(tool, tool),
                               L("Brakuje: " + ", ".join(miss)
                                 + ". Zainstaluj na stronie „Środowisko” — podgląd projektu "
                                 "i zapisane wyniki działają bez tego.",
                                 "Missing: " + ", ".join(miss)
                                 + ". Install it on the “Environment” page — the project "
                                 "preview and saved results work without it."), ok=False)

    def _tool_msg(self, tool, text, ok=True):
        w = getattr(self, f"{self.TOOL_PREFIX.get(tool, tool)}_msg", None)
        try:
            w.configure(text=text, text_color=(MUTED if ok else BAD))
        except (AttributeError, tk.TclError):
            pass

    # ── putting saved values into the forms (shared by the tools) ────────────
    @staticmethod
    def _set_entry(w, val):
        """Writes the value also into an inactive (dimmed) field — otherwise the field
        of a component the organism cannot have would keep the old path."""
        try:
            st = w.cget("state")
            if st != "normal":
                w.configure(state="normal")
            w.delete(0, "end")
            if val not in ("", None):
                w.insert(0, str(val))
            if st != "normal":
                w.configure(state=st)
        except (AttributeError, tk.TclError):
            pass

    @staticmethod
    def _set_text(w, val):
        try:
            w.delete("1.0", "end")
            if val:
                w.insert("1.0", str(val))
        except (AttributeError, tk.TclError):
            pass

    @staticmethod
    def _set_check(w, on):
        try:
            if on:
                w.select()
            else:
                w.deselect()
        except (AttributeError, tk.TclError):
            pass

    @staticmethod
    def _set_seg(seg, mapping, value, default=None):
        """PillSeg holds the Polish labels, while the save holds the canonical
        value."""
        back = {v: k for k, v in mapping.items()}
        lab = back.get(value, back.get(default))
        if lab is None:
            return
        try:
            seg.set(lab)
        except (AttributeError, tk.TclError):
            pass

    def _apply_lab(self, lab):
        """The reaction conditions from a saved result (a field shared by all the
        tools)."""
        for k, v in (lab or {}).items():
            try:
                self.lab[k].delete(0, "end")
                self.lab[k].insert(0, f"{float(v):g}")
            except (AttributeError, KeyError, ValueError, tk.TclError):
                pass

    def export_order(self):
        """The order sheet for the primers (and probes) of the genes in the current
        results."""
        if not self.results:
            messagebox.showinfo(APP_NAME, "Najpierw uruchom projektowanie albo otwórz wyniki.")
            return
        from gyracore_primer.assays import order
        has_probe = any(p.get("probe_seq") for d in self.results for p in d.get("pairs") or [])
        dlg = OrderDialog(self, has_probe)
        self.wait_window(dlg)
        opts = dlg.result
        if not opts:
            return
        rows = order.order_rows(self.results, **opts)
        if not rows:
            messagebox.showinfo(APP_NAME, "Brak par do zamówienia (żadna para nie spełnia "
                                          "wybranego warunku).")
            return
        dest = filedialog.asksaveasfilename(
            title="Zapisz arkusz zamówienia", defaultextension=".xlsx",
            initialfile=f"GyraCore_order_{time.strftime('%Y-%m-%d')}.xlsx",
            filetypes=[("Excel", "*.xlsx"), ("CSV", "*.csv")])
        if not dest:
            return
        try:
            dest = order.write_order(rows, dest, english=i18n.LANG == "en")
        except Exception as e:                               # noqa: BLE001
            messagebox.showerror(APP_NAME, f"Nie udało się zapisać: {e}")
            return
        if messagebox.askyesno(APP_NAME, f"Zapisano:\n{dest}\n\nOtworzyć teraz?"):
            env.open_path(dest)

    def export_validation(self):
        """Arkusz walidacji par w laboratorium (krzywa standardowa, kontrole)."""
        if not self.results:
            messagebox.showinfo(APP_NAME, "Najpierw uruchom projektowanie albo otwórz wyniki.")
            return
        from gyracore_primer.assays import validation
        dlg = ValidationDialog(self)
        self.wait_window(dlg)
        opts = dlg.result
        if not opts:
            return
        pairs = validation.validation_pairs(self.results, opts["which"])
        if not pairs:
            messagebox.showinfo(APP_NAME, "Brak par do walidacji (żadna para nie spełnia "
                                          "wybranego warunku).")
            return
        dest = filedialog.asksaveasfilename(
            title="Zapisz arkusz walidacji", defaultextension=".xlsx",
            initialfile=f"GyraCore_validation_{time.strftime('%Y-%m-%d')}.xlsx",
            filetypes=[("Excel", "*.xlsx"), ("CSV", "*.csv")])
        if not dest:
            return
        try:
            dest = validation.write_worksheet(pairs, dest, english=i18n.LANG == "en",
                                                 points=opts["points"], reps=opts["reps"])
        except Exception as e:                               # noqa: BLE001
            messagebox.showerror(APP_NAME, f"Nie udało się zapisać: {e}")
            return
        if messagebox.askyesno(APP_NAME, f"Zapisano:\n{dest}\n\nOtworzyć teraz?"):
            env.open_path(dest)

    def export_index(self):
        """The report of the whole project as one HTML file: the tree of results, both
        language versions and printing on a white sheet. The PDF is made from it
        with the "Print" button, so it agrees with what is on the screen at that
        moment — the scope and the language."""
        if not self.results and not self._proj_analyses():
            messagebox.showinfo(APP_NAME, tr("Najpierw uruchom projektowanie albo "
                                             "otwórz wyniki."))
            return
        dest = filedialog.asksaveasfilename(
            parent=self, title=tr("Zapisz raport projektu"), defaultextension=".html",
            initialfile=f"GyraCore_primers_{time.strftime('%Y-%m-%d')}.html",
            filetypes=[("HTML", "*.html")])
        if not dest:
            return
        first = (self.results or [{}])[0]
        mode = first.get("mode") or "main"
        try:
            modes = report.project_modes(self.results_dir) or (
                {mode: self.results} if self.results else {})
            dirs = report.project_dirs(self.results_dir) or {mode: self.results_dir}
            with open(dest, "w", encoding="utf-8") as fh:
                fh.write(report.interactive_html(
                    modes, report.project_title(self.results_dir), dirs=dirs,
                    analyses=report.project_analyses(self.results_dir),
                    data=report.project_data(self.results_dir),
                    linked=self._proj_linked()))
        except OSError as e:
            messagebox.showerror(APP_NAME, f"{tr('Nie udało się zapisać')}: {e}")
            return
        if messagebox.askyesno(APP_NAME, f"{tr('Zapisano')}:\n{dest}\n\n"
                               + L("PDF zrobisz z tego raportu przyciskiem „Drukuj”. "
                                   "Otworzyć teraz?",
                                   "You make a PDF from this report with the “Print” button. "
                                   "Open it now?")):
            env.open_path(dest)

    def export_audit(self):
        """The reviewer pack for primer design.

        The same as in the tools: the code that computed the result, the call with
        the parameters used, the full list of the profile's thresholds and the
        sources. It is saved where the user points — it is meant to go to a
        reviewer, not to stay in the project folder.
        """
        if not self.results:
            messagebox.showinfo(APP_NAME, tr("Najpierw uruchom projektowanie albo "
                                             "otwórz wyniki."))
            return
        dest = filedialog.asksaveasfilename(
            parent=self, title=tr("Zapisz paczkę dla recenzenta"), defaultextension=".html",
            initialfile=f"GyraCore_reviewer_pack_{time.strftime('%Y-%m-%d')}.html",
            filetypes=[("HTML", "*.html")])
        if not dest:
            return
        try:
            page = report.design_audit_html(self.results_dir)
            with open(dest, "w", encoding="utf-8") as fh:
                fh.write(page)
        except ValueError:
            messagebox.showinfo(APP_NAME, tr("Najpierw uruchom projektowanie albo "
                                             "otwórz wyniki."))
            return
        except OSError as e:
            messagebox.showerror(APP_NAME, f"{tr('Nie udało się zapisać')}: {e}")
            return
        if messagebox.askyesno(APP_NAME, f"{tr('Zapisano')}:\n{dest}\n\n"
                               + L("Paczka ma kod, który policzył wynik, wywołania z "
                                   "użytymi parametrami, progi i źródła. PDF zrobisz z "
                                   "niej przyciskiem „Drukuj”. Otworzyć teraz?",
                                   "The pack holds the code that computed the result, the "
                                   "calls with the parameters used, the thresholds and the "
                                   "references. You make a PDF from it with the “Print” "
                                   "button. Open it now?")):
            env.open_path(dest)

    # ══════════════════════════════════════════════════════════════════════════
    #  STRONA: DANE I BAZY
    # ══════════════════════════════════════════════════════════════════════════
    # ── strona „Klonowanie” ──────────────────────────────────────────────────
    CLON_STOP = {"Zostaw kodon stop": True, "Pomiń (znacznik C)": False}
    CLON_EXAMPLE = ("Gapdh", "EcoRI", "NotI")

    def _page_cloning(self, p):
        p.grid_columnconfigure(0, weight=2, uniform="c")
        p.grid_columnconfigure(1, weight=3, uniform="c")
        p.grid_rowconfigure(1, weight=1)
        hdr = ctk.CTkFrame(p, fg_color="transparent")
        hdr.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        ctk.CTkLabel(hdr, text="Klonowanie", font=_font(24, "bold"),
                     text_color=INK).pack(side="left")
        left = ctk.CTkScrollableFrame(p, fg_color="transparent")
        left.grid(row=1, column=0, sticky="nsew", padx=(0, 12))

        c = Card(left, "1. Co klonujemy", "Symbol genu albo akcesja wariantu — ORF (od ATG do "
                                          "kodonu stop) program bierze z adnotacji CDS, nie "
                                          "zgaduje ramki odczytu. Możesz też wkleić sam ORF.")
        c.pack(fill="x", pady=(0, 12))
        self.clon_gene = ctk.CTkEntry(c, height=34, placeholder_text=tr("np. Gapdh albo NM_008084.4"))
        self.clon_gene.pack(fill="x", padx=18, pady=(12, 6))
        ctk.CTkLabel(c, text="albo wklej sekwencję ORF (ATG…stop)", font=_font(11),
                     text_color=MUTED, anchor="w").pack(fill="x", padx=18, pady=(4, 2))
        self.clon_seq = ctk.CTkTextbox(c, height=60, font=_font(12, mono=True), corner_radius=10,
                                       border_width=1, border_color=LINE, fg_color=CARD2,
                                       wrap="char")
        self.clon_seq.pack(fill="x", padx=18, pady=(0, 10))
        row = ctk.CTkFrame(c, fg_color="transparent")
        row.pack(fill="x", padx=18, pady=(2, 16))
        ghost_button(row, "Przykład", self._cloning_example, width=100).pack(side="left", padx=8)
        ghost_button(row, "Wyczyść", self._cloning_clear, width=90).pack(side="left")

        self._tool_data_card(left, "cloning")

        c = Card(left, "2. Ogony starterów", "Miejsce restrykcyjne (nazwa jak w REBASE, np. "
                                             "EcoRI) albo własna nakładka na wektor "
                                             "(Gibson / In-Fusion). Puste pole = bez ogonu.")
        c.pack(fill="x", pady=(0, 12))
        g = ctk.CTkFrame(c, fg_color="transparent")
        g.pack(fill="x", padx=18, pady=(10, 4))
        g.grid_columnconfigure((1, 2), weight=1, uniform="e")
        self.clon_enz, self.clon_extra = {}, {}
        for i, (key, lab_) in enumerate((("F", "Starter F (5′ ORF)"),
                                         ("R", "Starter R (3′ ORF)"))):
            ctk.CTkLabel(g, text=lab_, font=_font(11), text_color=MUTED, anchor="w").grid(
                row=2 * i, column=0, columnspan=3, sticky="w", pady=(6 if i else 0, 2))
            e = ctk.CTkEntry(g, height=32, width=110, placeholder_text=tr("enzym"))
            e.grid(row=2 * i + 1, column=0, sticky="w")
            self.clon_enz[key] = e
            x = ctk.CTkEntry(g, height=32, placeholder_text=tr("własny ogon 5′ (opcjonalnie)"))
            x.grid(row=2 * i + 1, column=1, columnspan=2, sticky="we", padx=(8, 0))
            self.clon_extra[key] = x
        self.clon_enz_hint = fitwrap(ctk.CTkLabel(c, text="", font=_font(11), text_color=MUTED,
                                                  anchor="w", justify="left", wraplength=300))
        self.clon_enz_hint.pack(fill="x", padx=18, pady=(8, 2))
        sug = ctk.CTkFrame(c, fg_color="transparent")
        sug.pack(fill="x", padx=18, pady=(2, 14))
        ctk.CTkLabel(sug, text="Częste: " + ", ".join(cloning.SUGGESTED[:10]),
                     font=_font(11), text_color=MUTED, anchor="w", justify="left",
                     wraplength=300).pack(fill="x")

        c = Card(left, "3. Białko i ramka odczytu")
        c.pack(fill="x", pady=(0, 12))
        ctk.CTkLabel(c, text="Kodon stop", font=_font(11), text_color=MUTED, anchor="w").pack(
            fill="x", padx=18, pady=(10, 2))
        self.clon_stop = PillSeg(c, values=list(self.CLON_STOP))
        self.clon_stop.set("Zostaw kodon stop")
        self.clon_stop.pack(anchor="w", padx=18, pady=(0, 8))
        self.clon_frame = ctk.CTkCheckBox(c, text="Zachowaj ramkę odczytu (fuzja N-końcowa)",
                                          font=_font(12), checkbox_width=20, checkbox_height=20)
        self.clon_frame.pack(anchor="w", padx=18, pady=(2, 4))
        row = ctk.CTkFrame(c, fg_color="transparent")
        row.pack(fill="x", padx=18, pady=(4, 14))
        ctk.CTkLabel(row, text="Zasady ochronne przed miejscem:", font=_font(11),
                     text_color=MUTED).pack(side="left")
        self.clon_guard = ctk.CTkEntry(row, width=54, height=30)
        self.clon_guard.insert(0, str(cloning.GUARD_N))
        self.clon_guard.pack(side="left", padx=8)

        c = Card(left, "4. Sekwencjonowanie (Sanger)",
                 "Plan sprawdzenia konstruktu: ile reakcji i jakimi starterami odczytać cały "
                 "produkt. Brzegi wstawki zwykle czyta się starterami z wektora.")
        c.pack(fill="x", pady=(0, 12))
        self.clon_sanger = ctk.CTkCheckBox(c, text="Zaplanuj sekwencjonowanie produktu",
                                           font=_font(12), checkbox_width=20,
                                           checkbox_height=20)
        self.clon_sanger.pack(anchor="w", padx=18, pady=(10, 4))
        row = ctk.CTkFrame(c, fg_color="transparent")
        row.pack(fill="x", padx=18, pady=(2, 6))
        ctk.CTkLabel(row, text="Użyteczny odczyt (zasad):", font=_font(11),
                     text_color=MUTED).pack(side="left")
        self.clon_read = ctk.CTkEntry(row, width=66, height=30)
        self.clon_read.insert(0, str(sanger.READ_USABLE))
        self.clon_read.pack(side="left", padx=8)
        self.clon_both = ctk.CTkCheckBox(c, text="Odczyt z obu nici", font=_font(12),
                                         checkbox_width=20, checkbox_height=20)
        self.clon_both.select()
        self.clon_both.pack(anchor="w", padx=18, pady=(2, 16))

        cons, right = self._tool_right(p, "cloning", title="Startery")
        self.clon_msg = fitwrap(ctk.CTkLabel(
            cons, text="Podaj gen i kliknij „Projektuj”.", font=_font(12), text_color=MUTED,
            anchor="w", justify="left", wraplength=300))
        self.clon_msg.pack(fill="x", padx=18, pady=(4, 4))
        self._data_line(cons, "cloning")
        self._tool_actions(cons, "cloning", "Projektuj", self._cloning_run)
        self.clon_out = ctk.CTkScrollableFrame(right, fg_color="transparent")
        self.clon_out.pack(fill="both", expand=True, padx=8, pady=(0, 10))
        self._tool_register("cloning", self._cloning_collect, self._cloning_apply,
                            self._cloning_run, self._cloning_label)
        self.clon_gene.bind("<Return>", lambda _e=None: (self._cloning_run(), "break")[1])
        for w in (self.clon_gene, self.clon_seq):
            w.bind("<KeyRelease>", lambda _e=None: self._data_line_refresh("cloning"), add="+")
        self._cloning_hint()

    def _cloning_hint(self):
        names = [self.clon_enz[k].get().strip() for k in ("F", "R")]
        parts = []
        for k, n in zip(("F", "R"), names):
            if not n:
                continue
            try:
                info = cloning.enzyme_info(n)
            except ImportError:       # a window without the computation part
                return
            parts.append(f"{k}: {info['name']} {info['site']} · {info['ends']}" if info
                         else L(f"{k}: nie znam enzymu „{n}”", f"{k}: unknown enzyme “{n}”"))
        try:
            self.clon_enz_hint.configure(text="\n".join(parts) or L(
                "Enzymy z bazy REBASE (Biopython) — wpisz nazwę, a program pokaże miejsce "
                "cięcia i sprawdzi, czy nie występuje ono wewnątrz insertu.",
                "Enzymes from REBASE (Biopython) — type a name and the program shows the site "
                "and checks that it does not occur inside the insert."),
                text_color=BAD if any("nie znam" in p or "unknown" in p for p in parts) else MUTED)
        except (AttributeError, tk.TclError):
            pass

    def _cloning_example(self):
        gene, ef, er = self.CLON_EXAMPLE
        self.clon_gene.delete(0, "end")
        self.clon_gene.insert(0, gene)
        self.clon_seq.delete("1.0", "end")
        for k, v in (("F", ef), ("R", er)):
            self.clon_enz[k].delete(0, "end")
            self.clon_enz[k].insert(0, v)
            self.clon_extra[k].delete(0, "end")
        self._cloning_hint()

    def _cloning_clear(self):
        self.clon_gene.delete(0, "end")
        self.clon_seq.delete("1.0", "end")
        for k in ("F", "R"):
            self.clon_enz[k].delete(0, "end")
            self.clon_extra[k].delete(0, "end")
        self._cloning_hint()

    def _cloning_collect(self):
        """The input and the settings of the cloning — just enough to repeat the same
        analysis."""
        return ({"query": self.clon_gene.get().strip(),
                 "text": self.clon_seq.get("1.0", "end").strip()},
                {"enz_f": self.clon_enz["F"].get().strip(),
                 "enz_r": self.clon_enz["R"].get().strip(),
                 "extra_f": self.clon_extra["F"].get().strip(),
                 "extra_r": self.clon_extra["R"].get().strip(),
                 "keep_stop": self.CLON_STOP.get(self.clon_stop.get(), True),
                 "keep_frame": bool(self.clon_frame.get()),
                 "guard_n": self.clon_guard.get().strip(),
                 "sanger": bool(self.clon_sanger.get()),
                 "read_usable": self.clon_read.get().strip(),
                 "both_strands": bool(self.clon_both.get()),
                 "lab": self._oligo_lab()})

    def _cloning_apply(self, inp, settings):
        """Puts the saved input into the form (without computing)."""
        s = settings or {}
        self._set_entry(self.clon_gene, (inp or {}).get("query", ""))
        self._set_text(self.clon_seq, (inp or {}).get("text", ""))
        self._set_entry(self.clon_enz["F"], s.get("enz_f", ""))
        self._set_entry(self.clon_enz["R"], s.get("enz_r", ""))
        self._set_entry(self.clon_extra["F"], s.get("extra_f", ""))
        self._set_entry(self.clon_extra["R"], s.get("extra_r", ""))
        self._set_seg(self.clon_stop, self.CLON_STOP, s.get("keep_stop", True), True)
        self._set_check(self.clon_frame, s.get("keep_frame"))
        self._set_entry(self.clon_guard, s.get("guard_n", ""))
        self._set_check(self.clon_sanger, s.get("sanger"))
        self._set_entry(self.clon_read, s.get("read_usable", ""))
        self._set_check(self.clon_both, s.get("both_strands"))
        self._apply_lab(s.get("lab"))
        self._cloning_hint()

    def _cloning_label(self):
        """A short description for the file name: the gene symbol or the beginning of
        the sequence."""
        try:
            return (self.clon_gene.get().strip()
                    or cloning.clean(self.clon_seq.get("1.0", "end"))[:12])
        except (AttributeError, tk.TclError):
            return ""

    def _cloning_run(self):
        if getattr(self, "_clon_busy", False):
            return
        self._cloning_hint()
        query = self.clon_gene.get().strip()
        text = self.clon_seq.get("1.0", "end").strip()
        if not query and not text:
            self.clon_msg.configure(text=L("Podaj symbol genu albo wklej sekwencję ORF.",
                                           "Enter a gene symbol or paste an ORF sequence."),
                                    text_color=BAD)
            return
        if query and not self._tool_paths("cloning").get("local_index"):
            self.clon_msg.configure(text=L(
                "Nie ma lokalnej bazy sekwencji — pobierz dane na stronie „Dane i bazy” albo "
                "wklej sekwencję ORF.", "No local sequence database — download data on the "
                "“Data and databases” page or paste an ORF sequence."), text_color=BAD)
            return
        try:
            guard = max(0, min(20, int(self.clon_guard.get().strip() or 0)))
        except ValueError:
            self.clon_msg.configure(text=L("Liczba zasad ochronnych: podaj liczbę 0–20.",
                                           "Protective bases: enter a number 0–20."),
                                    text_color=BAD)
            return
        try:
            read_usable = int(self.clon_read.get().strip() or sanger.READ_USABLE)
        except ValueError:
            self.clon_msg.configure(text=L("Użyteczny odczyt: podaj liczbę zasad (300–900).",
                                           "Usable read: enter a number of bases (300–900)."),
                                    text_color=BAD)
            return
        opts = {"enz_f": self.clon_enz["F"].get().strip(),
                "enz_r": self.clon_enz["R"].get().strip(),
                "extra_f": self.clon_extra["F"].get().strip(),
                "extra_r": self.clon_extra["R"].get().strip(),
                "keep_stop": self.CLON_STOP.get(self.clon_stop.get(), True),
                "keep_frame": bool(self.clon_frame.get()), "guard_n": guard,
                "sanger": ({"read_usable": read_usable,
                            "both_strands": bool(self.clon_both.get())}
                           if self.clon_sanger.get() else None)}
        lab = self._oligo_lab()
        db = self._tool_paths("cloning").get("local_index") or ""
        self._clon_busy = True
        gen = self._tool_started("cloning")
        self.clon_msg.configure(text=L("Projektuję…", "Designing…"), text_color=MUTED)

        def work():
            try:
                res = self.bridge.cloning(query, text, db, lab, opts)
                if self._tool_live("cloning", gen):      # porzucone liczenie pomijamy
                    self.q.put(("cloning_done", res))
            except Exception as e:                           # noqa: BLE001
                if self._tool_live("cloning", gen):
                    self.q.put(("cloning_error", f"{type(e).__name__}: {e}"))
        threading.Thread(target=work, daemon=True).start()

    def _on_cloning_error(self, msg):
        self._clon_busy = False
        self._tool_running("cloning", False)
        self._tool_cancel_cmp()
        msg = msg.split(": ", 1)[1] if msg.startswith(("ValueError: ", "RuntimeError: ")) else msg
        self.clon_msg.configure(text=tr(msg), text_color=BAD)

    def _on_cloning_done(self, res):
        self._clon_busy = False
        self._tool_running("cloning", False)
        self._tool_show("cloning", "cloning", lambda: self._cloning_render(res), res)

    def _clon_primer_card(self, parent, key, pr, label):
        c = ctk.CTkFrame(parent, fg_color=CARD, corner_radius=12, border_width=1,
                         border_color=LINE)
        c.pack(fill="x", pady=(0, 10), padx=4)
        top = ctk.CTkFrame(c, fg_color="transparent")
        top.pack(fill="x", padx=16, pady=(10, 0))
        ctk.CTkLabel(top, text=label, font=_font(13, "bold"), text_color=INK).pack(side="left")
        ctk.CTkButton(top, text=tr("kopiuj"), width=62, height=22, corner_radius=6,
                      fg_color="transparent", border_width=1, border_color=LINE,
                      text_color=INK, hover_color=CARD2, font=_font(11),
                      command=lambda s=pr["seq"]: self._copy(s)).pack(side="right")
        fitwrap(ctk.CTkLabel(c, text=f"5′-{pr['seq']}-3′", font=_font(13, mono=True),
                             text_color=BRAND_LIGHT, anchor="w", justify="left",
                             wraplength=300)).pack(fill="x", padx=16, pady=(2, 0))
        parts = [(pr["guard"], L("ochronne", "protective")), (pr["site"], pr["enzyme"]),
                 (pr["fill"], L("ramka", "frame")), (pr["extra"], L("własny ogon", "own tail")),
                 (pr["anneal"], L("część wiążąca", "annealing part"))]
        txt = " + ".join(f"{s} ({n})" for s, n in parts if s)
        fitwrap(ctk.CTkLabel(c, text=txt, font=_font(11), text_color=MUTED, anchor="w",
                             justify="left", wraplength=300)).pack(fill="x", padx=16, pady=(2, 0))
        self._oligo_kv(c, [
            (L("DŁUGOŚĆ", "LENGTH"), f"{pr['len']} nt", "ok"),
            (L("TM WIĄŻĄCEJ", "ANNEAL TM"), f"{pr['tm_anneal']:.1f} °C",
             "ok" if pr["tm_anneal"] >= cloning.ANNEAL_TM else "warn"),
            (L("TM CAŁEGO", "FULL TM"), f"{pr['tm_full']:.1f} °C", "ok"),
            ("GC", f"{pr['gc']:.0f} %", "ok"),
            (L("SPINKA", "HAIRPIN"), f"{pr['hairpin']:.0f} °C",
             "warn" if pr["hairpin"] > cloning.STRUCT_WARN else "ok"),
            ("HOMODIMER", f"{pr['homodimer']:.0f} °C",
             "warn" if pr["homodimer"] > cloning.STRUCT_WARN else "ok")])
        ctk.CTkFrame(c, fg_color="transparent", height=6, width=4).pack(pady=(0, 4))

    def _cloning_render(self, res):
        for w in self.clon_out.winfo_children():
            w.destroy()
        src, orf = res.get("source") or {}, res["orf"]
        n = len(res["notes"])
        self.clon_msg.configure(
            text=(L(f"{src.get('accession', '')} · {src.get('label', '')} · uwagi: {n}",
                    f"{src.get('accession', '')} · {src.get('label', '')} · notes: {n}")
                  if n else L(f"{src.get('accession', '')} · {src.get('label', '')} — bez uwag",
                              f"{src.get('accession', '')} · {src.get('label', '')} — no notes")),
            text_color=WARN if n else OK)
        head = ctk.CTkFrame(self.clon_out, fg_color=CARD, corner_radius=12, border_width=1,
                            border_color=LINE)
        head.pack(fill="x", pady=(0, 10), padx=4)
        ctk.CTkLabel(head, text=L("Insert", "Insert"), font=_font(13, "bold"),
                     text_color=INK, anchor="w").pack(fill="x", padx=16, pady=(10, 0))
        self._oligo_kv(head, [
            ("ORF", f"{orf['len']} nt", "ok"),
            (L("BIAŁKO", "PROTEIN"), f"{orf['aa']} aa", "ok"),
            (L("PRODUKT PCR", "PCR PRODUCT"), f"{res['product_len']} bp", "ok"),
            (L("KODON STOP", "STOP CODON"),
             orf["stop"] or "—" if res["keep_stop"] else L("pominięty", "omitted"), "ok"),
            ("HETERODIMER", f"{res['heterodimer']:.0f} °C",
             "warn" if res["heterodimer"] > cloning.STRUCT_WARN else "ok"),
            (L("MIEJSCA W INSERCIE", "SITES IN INSERT"),
             str(sum(x["n"] for x in res["internal_sites"])),
             "bad" if res["internal_sites"] else "ok")])
        if src.get("description"):
            fitwrap(ctk.CTkLabel(head, text=src["description"], font=_font(11), text_color=MUTED,
                                 anchor="w", justify="left", wraplength=300)).pack(
                fill="x", padx=16, pady=(2, 0))
        ctk.CTkFrame(head, fg_color="transparent", height=6, width=4).pack(pady=(0, 4))
        self._clon_primer_card(self.clon_out, "F", res["F"], L("Starter FORWARD (5′ ORF)",
                                                               "FORWARD primer (5′ of ORF)"))
        self._clon_primer_card(self.clon_out, "R", res["R"], L("Starter REVERSE (3′ ORF)",
                                                               "REVERSE primer (3′ of ORF)"))
        plan = res.get("sanger")
        if plan:
            c = ctk.CTkFrame(self.clon_out, fg_color=CARD, corner_radius=12, border_width=1,
                             border_color=LINE)
            c.pack(fill="x", pady=(0, 10), padx=4)
            ctk.CTkLabel(c, text=L("Sekwencjonowanie (Sanger)", "Sequencing (Sanger)"),
                         font=_font(13, "bold"), text_color=INK, anchor="w").pack(
                fill="x", padx=16, pady=(10, 0))
            full = plan["covered"] >= plan["region"][1] - plan["region"][0]
            self._oligo_kv(c, [
                (L("REAKCJE", "REACTIONS"), str(plan["n_reactions"]), "ok"),
                (L("STARTERY", "PRIMERS"), str(plan["n_primers"]), "ok"),
                (L("POKRYCIE", "COVERAGE"), f"{plan['covered']} / {plan['length']} nt",
                 "ok" if full else "bad"),
                (L("OBIE NICI", "BOTH STRANDS"), f"{plan['covered_both']} nt",
                 "ok" if plan["covered_both"] >= plan["length"] else "warn")])
            for i, r in enumerate(plan["primers"], start=1):
                a, b = r["covers"]
                if r["vector"]:
                    txt = L(f"{i}. nić {r['strand']} · starter z wektora · czyta "
                            f"{int(a) + 1}–{int(b)}",
                            f"{i}. strand {r['strand']} · vector primer · reads "
                            f"{int(a) + 1}–{int(b)}")
                    col = MUTED
                else:
                    txt = (f"{i}. {r['strand']} 5′-{r['seq']}-3′ · Tm {r['tm']:.1f} °C · "
                           f"GC {r['gc']:.0f} % · "
                           + L(f"poz. {r['start'] + 1} · czyta {int(a) + 1}–{int(b)}",
                               f"pos. {r['start'] + 1} · reads {int(a) + 1}–{int(b)}"))
                    col = INK
                rw = ctk.CTkFrame(c, fg_color="transparent")
                rw.pack(fill="x", padx=16, pady=(2, 0))
                fitwrap(ctk.CTkLabel(rw, text=txt, font=_font(11, mono=not r["vector"]),
                                     text_color=col, anchor="w", justify="left",
                                     wraplength=280)).pack(side="left", fill="x", expand=True)
                if not r["vector"]:
                    ctk.CTkButton(rw, text=tr("kopiuj"), width=56, height=20, corner_radius=6,
                                  fg_color="transparent", border_width=1, border_color=LINE,
                                  text_color=INK, hover_color=CARD2, font=_font(10),
                                  command=lambda sq=r["seq"]: self._copy(sq)).pack(side="right")
            for x in plan["notes"]:
                bullet_row(c, tr(x), WARN, 11, 290).pack(fill="x", padx=16, pady=(2, 0))
            ctk.CTkFrame(c, fg_color="transparent", height=6, width=4).pack(pady=(0, 4))
        if res["notes"]:
            c = ctk.CTkFrame(self.clon_out, fg_color=CARD, corner_radius=12, border_width=1,
                             border_color=WARN)
            c.pack(fill="x", pady=(0, 10), padx=4)
            ctk.CTkLabel(c, text=L("Uwagi", "Notes"), font=_font(13, "bold"), text_color=INK,
                         anchor="w").pack(fill="x", padx=16, pady=(10, 2))
            for x in res["notes"]:
                col = BAD if ("tnie wewnątrz" in x or "cuts inside" in x) else WARN
                bullet_row(c, tr(x), col, 12, 290).pack(fill="x", padx=16, pady=(1, 0))
            ctk.CTkFrame(c, fg_color="transparent", height=6, width=4).pack(pady=(0, 4))
        fitwrap(ctk.CTkLabel(self.clon_out, text=L(
            "Temperaturę przyłączania wybiera się po Tm części wiążącej (bez ogonu) [47]. "
            "Zasady ochronne: 6 zasad przed miejscem restrykcyjnym (Addgene 3–6, MIT 4–8) "
            "[47] [48]. Enzym nie może ciąć wewnątrz insertu [47]. Miejsca enzymów: REBASE "
            "przez Biopython [50]. ORF z adnotacji CDS — program nie zgaduje ramki odczytu.",
            "Choose the annealing temperature from the Tm of the annealing part, without the "
            "tail [47]. Protective bases: 6 before the restriction site (Addgene 3–6, MIT 4–8) "
            "[47] [48]. The enzyme must not cut inside the insert [47]. Enzyme sites: REBASE "
            "via Biopython [50]. The ORF comes from the CDS annotation — the program does not "
            "guess the reading frame."), font=_font(11), text_color=MUTED, anchor="w",
            justify="left", wraplength=300)).pack(fill="x", padx=16, pady=(4, 10))

    # ── strona „Genotypowanie” ───────────────────────────────────────────────
    SNP_KINDS = {"ARMS (dwie reakcje)": "arms", "tetra-ARMS (jedna reakcja)": "tetra",
                 "HRM (krzywa topnienia)": "hrm"}
    SNP_EXAMPLE = ("CTTGTCTCCAAGTACCCATTTAGTAGACAAATCGTTCCATCACCAATTCGCTGGTTGTTGAACTATACGACCGGGGCACACTGCACTCAGTTCCCATTTAGAGGATCCTAGCCTAGCTAC"
                   "GCGTTTGCGCATCAGGCTGTCCCATACATCAAGCGGTTCCCCTCAAATTATCCGGACTCGGTAAGGGCAGCGAGTAAATATTTTACAATA[C/T]GTTTCTTGTCAATCTGCTGCTTTGT"
                   "ACGCGTCACAGTTACTCGGCGAAGGCCCGTCTTTTTGCTGACCAGGAAATTTCACAGCTGAGCCTAGCTTCCTAAATCCATTTGCGCGGGAAACACGGGACATGTCAACGGTCCTAGCCA"
                   "GCAGTTCTAGACAGTCTGAGCGATCCTCCGTGACTCGGCATACACGGACCTTTCCGCTTCTTGA")

    def _page_snp(self, p):
        p.grid_columnconfigure(0, weight=2, uniform="s")
        p.grid_columnconfigure(1, weight=3, uniform="s")
        p.grid_rowconfigure(1, weight=1)
        hdr = ctk.CTkFrame(p, fg_color="transparent")
        hdr.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        ctk.CTkLabel(hdr, text="Genotypowanie SNP", font=_font(24, "bold"),
                     text_color=INK).pack(side="left")
        left = ctk.CTkScrollableFrame(p, fg_color="transparent")
        left.grid(row=1, column=0, sticky="nsew", padx=(0, 12))

        c = Card(left, "1. Wariant", "Numer rs (allele i położenie z Ensembl, sekwencja "
                                     "z pobranego genomu) albo własna sekwencja z zaznaczonym "
                                     "SNP: ACGT[A/G]TTCA (można też kodem IUPAC: R, Y, S, W, K, M).")
        c.pack(fill="x", pady=(0, 12))
        self.snp_rs = ctk.CTkEntry(c, height=34, placeholder_text=tr("np. rs1801133"))
        self.snp_rs.pack(fill="x", padx=18, pady=(12, 6))
        ctk.CTkLabel(c, text="albo wklej sekwencję z SNP", font=_font(11), text_color=MUTED,
                     anchor="w").pack(fill="x", padx=18, pady=(4, 2))
        self.snp_seq = ctk.CTkTextbox(c, height=68, font=_font(12, mono=True), corner_radius=10,
                                      border_width=1, border_color=LINE, fg_color=CARD2,
                                      wrap="char")
        self.snp_seq.pack(fill="x", padx=18, pady=(0, 10))
        for w in (self.snp_rs, self.snp_seq):
            w.bind("<KeyRelease>", lambda _e=None: self._data_line_refresh("snp"), add="+")
        row = ctk.CTkFrame(c, fg_color="transparent")
        row.pack(fill="x", padx=18, pady=(2, 16))
        ghost_button(row, "Przykład", self._snp_example, width=100).pack(side="left", padx=8)
        ghost_button(row, "Wyczyść", self._snp_clear, width=90).pack(side="left")

        self._tool_data_card(left, "snp")

        c = Card(left, "2. Oznaczenia")
        c.pack(fill="x", pady=(0, 12))
        self.snp_kind = {}
        for i, (lab_, key) in enumerate(self.SNP_KINDS.items()):
            b = ctk.CTkCheckBox(c, text=lab_, font=_font(12), checkbox_width=20,
                                checkbox_height=20)
            if key in ("arms", "hrm"):
                b.select()
            b.pack(anchor="w", padx=18, pady=(10 if i == 0 else 4, 4 if i < 2 else 14))
            self.snp_kind[key] = b

        c = Card(left, "3. Ustawienia")
        c.pack(fill="x", pady=(0, 12))
        self.snp_mm = ctk.CTkCheckBox(c, text="Celowe drugie niedopasowanie (ARMS)",
                                      font=_font(12), checkbox_width=20, checkbox_height=20)
        self.snp_mm.select()
        self.snp_mm.pack(anchor="w", padx=18, pady=(10, 6))
        g = ctk.CTkFrame(c, fg_color="transparent")
        g.pack(fill="x", padx=18, pady=(2, 14))
        self.snp_lim = {}
        for i, (key, lab_, dv) in enumerate((("arms", "Produkt ARMS (bp)", snp.ARMS_AMP),
                                             ("hrm", "Amplikon HRM (bp)", snp.HRM_AMP))):
            ctk.CTkLabel(g, text=lab_, font=_font(11), text_color=MUTED, anchor="w").grid(
                row=2 * i, column=0, columnspan=3, sticky="w", pady=(6 if i else 0, 2))
            e1 = ctk.CTkEntry(g, width=66, height=30)
            e1.insert(0, str(dv[0]))
            e1.grid(row=2 * i + 1, column=0, sticky="w")
            ctk.CTkLabel(g, text="–", font=_font(12), text_color=MUTED).grid(
                row=2 * i + 1, column=1, padx=6)
            e2 = ctk.CTkEntry(g, width=66, height=30)
            e2.insert(0, str(dv[1]))
            e2.grid(row=2 * i + 1, column=2, sticky="w")
            self.snp_lim[key] = (e1, e2)

        cons, right = self._tool_right(p, "snp")
        self.snp_msg = fitwrap(ctk.CTkLabel(
            cons, text="Podaj numer rs albo wklej sekwencję i kliknij „Projektuj”.",
            font=_font(12), text_color=MUTED, anchor="w", justify="left", wraplength=300))
        self.snp_msg.pack(fill="x", padx=18, pady=(4, 4))
        self._data_line(cons, "snp")
        self._tool_actions(cons, "snp", "Projektuj", self._snp_run)
        self.snp_out = ctk.CTkScrollableFrame(right, fg_color="transparent")
        self.snp_out.pack(fill="both", expand=True, padx=8, pady=(0, 10))
        self._tool_register("snp", self._snp_collect, self._snp_apply,
                            self._snp_run, self._snp_label)
        self.snp_rs.bind("<Return>", lambda _e=None: (self._snp_run(), "break")[1])

    def _snp_example(self):
        self.snp_rs.delete(0, "end")
        self.snp_seq.delete("1.0", "end")
        self.snp_seq.insert("1.0", self.SNP_EXAMPLE)

    def _snp_clear(self):
        self.snp_rs.delete(0, "end")
        self.snp_seq.delete("1.0", "end")

    def _snp_collect(self):
        """The input and the settings of the genotyping — just enough to repeat the
        same analysis."""
        return ({"rs": self.snp_rs.get().strip(),
                 "text": self.snp_seq.get("1.0", "end").strip()},
                {"kinds": [k for k, b in self.snp_kind.items() if b.get()],
                 "mismatch": bool(self.snp_mm.get()),
                 "limits": {k: [e1.get().strip(), e2.get().strip()]
                            for k, (e1, e2) in self.snp_lim.items()},
                 "organism": (self._org() or {}).get("name", ""),
                 "lab": self._oligo_lab()})

    def _snp_apply(self, inp, settings):
        s = settings or {}
        self._set_entry(self.snp_rs, (inp or {}).get("rs", ""))
        self._set_text(self.snp_seq, (inp or {}).get("text", ""))
        kinds = set(s.get("kinds") or [])
        for k, b in self.snp_kind.items():
            self._set_check(b, k in kinds)
        self._set_check(self.snp_mm, s.get("mismatch"))
        for k, (e1, e2) in self.snp_lim.items():
            lim = (s.get("limits") or {}).get(k) or []
            if len(lim) == 2:
                self._set_entry(e1, lim[0])
                self._set_entry(e2, lim[1])
        self._apply_lab(s.get("lab"))

    def _snp_label(self):
        try:
            return (self.snp_rs.get().strip()
                    or snp.clean(self.snp_seq.get("1.0", "end"))[:12])
        except (AttributeError, tk.TclError):
            return ""

    def _snp_run(self):
        if getattr(self, "_snp_busy", False):
            return
        rs = self.snp_rs.get().strip()
        text = self.snp_seq.get("1.0", "end").strip()
        if not rs and not text:
            self.snp_msg.configure(text=L("Podaj numer rs albo wklej sekwencję z SNP.",
                                          "Enter an rs number or paste a sequence with the SNP."),
                                   text_color=BAD)
            return
        kinds = [k for k, b in self.snp_kind.items() if b.get()]
        if not kinds:
            self.snp_msg.configure(text=L("Zaznacz co najmniej jedno oznaczenie.",
                                          "Select at least one assay."), text_color=BAD)
            return
        lim = {}
        for key, (e1, e2) in self.snp_lim.items():
            try:
                lo, hi = int(e1.get().strip()), int(e2.get().strip())
            except ValueError:
                self.snp_msg.configure(text=L("Zakresy długości: podaj liczby.",
                                              "Size ranges: enter numbers."), text_color=BAD)
                return
            if lo < 40 or hi <= lo:
                self.snp_msg.configure(text=L("Zakresy długości: min ≥ 40 i min < max.",
                                              "Size ranges: min ≥ 40 and min < max."),
                                       text_color=BAD)
                return
            lim[key] = (lo, hi)
        opts = {"kinds": kinds, "mismatch": bool(self.snp_mm.get()),
                "amp": lim["arms"], "hrm_amp": lim["hrm"]}
        lab = self._oligo_lab()
        org = (self._tool_org("snp") or {}).get("name", "")
        gdb = self._tool_paths("snp").get("genome_db") or ""
        self._snp_busy = True
        gen = self._tool_started("snp")
        self.snp_msg.configure(text=L("Projektuję…", "Designing…"), text_color=MUTED)

        def work():
            try:
                res = self.bridge.snp(rs, text, org, gdb, lab, opts)
                if self._tool_live("snp", gen):
                    self.q.put(("snp_done", res))
            except Exception as e:                           # noqa: BLE001
                if self._tool_live("snp", gen):
                    self.q.put(("snp_error", f"{type(e).__name__}: {e}"))
        threading.Thread(target=work, daemon=True).start()

    def _on_snp_error(self, msg):
        self._snp_busy = False
        self._tool_running("snp", False)
        self._tool_cancel_cmp()
        msg = msg.split(": ", 1)[1] if msg.startswith(("ValueError: ", "RuntimeError: ")) else msg
        self.snp_msg.configure(text=tr(msg), text_color=BAD)

    def _on_snp_done(self, res):
        self._snp_busy = False
        self._tool_running("snp", False)
        self._tool_show("snp", "snp", lambda: self._snp_render(res), res)

    def _snp_primer_row(self, parent, title, p, extra=""):
        rw = ctk.CTkFrame(parent, fg_color="transparent")
        rw.pack(fill="x", padx=16, pady=(4, 0))
        fitwrap(ctk.CTkLabel(rw, text=title, font=_font(11, "bold"), text_color=MUTED,
                             anchor="w", wraplength=260)).pack(side="left", fill="x", expand=True)
        ctk.CTkButton(rw, text=tr("kopiuj"), width=56, height=20, corner_radius=6,
                      fg_color="transparent", border_width=1, border_color=LINE,
                      text_color=INK, hover_color=CARD2, font=_font(10),
                      command=lambda s=p["seq"]: self._copy(s)).pack(side="right")
        fitwrap(ctk.CTkLabel(parent, text=f"5′-{p['seq']}-3′", font=_font(12, mono=True),
                             text_color=BRAND_LIGHT, anchor="w", justify="left",
                             wraplength=300)).pack(fill="x", padx=16)
        det = (f"{p['len']} nt · Tm {p['tm']:.1f} °C · GC {p['gc']:.0f} %" + extra)
        fitwrap(ctk.CTkLabel(parent, text=det, font=_font(11), text_color=MUTED, anchor="w",
                             justify="left", wraplength=300)).pack(fill="x", padx=16)

    def _snp_notes(self, parent, notes, col=WARN):
        for x in notes:
            bullet_row(parent, tr(x), col, 11, 290).pack(fill="x", padx=16, pady=(2, 0))

    def _snp_card(self, title, border=LINE):
        c = ctk.CTkFrame(self.snp_out, fg_color=CARD, corner_radius=12, border_width=1,
                         border_color=border)
        c.pack(fill="x", pady=(0, 10), padx=4)
        ctk.CTkLabel(c, text=title, font=_font(13, "bold"), text_color=INK, anchor="w").pack(
            fill="x", padx=16, pady=(10, 2))
        return c

    def _snp_render(self, res):
        for w in self.snp_out.winfo_children():
            w.destroy()
        a0, a1 = res["alleles"]
        var = res.get("variant") or {}
        head = L(f"{res['name'] or 'SNP'} · {a0}/{a1}", f"{res['name'] or 'SNP'} · {a0}/{a1}")
        if var.get("chrom"):
            head += f" · chr{var['chrom']}:{var['pos']}"
        if res.get("source"):
            head += " · " + res["source"]
        self.snp_msg.configure(text=head, text_color=OK if not res["errors"] else WARN)
        c = self._snp_card(L("Wariant", "Variant"))
        items = [(L("ALLELE", "ALLELES"), f"{a0}/{a1}", "ok"),
                 (L("KLASA SNP", "SNP CLASS"), str(res["class"] or "—"),
                  "warn" if res["class"] in (3, 4) else "ok")]
        if var.get("maf") is not None:
            items.append(("MAF", f"{float(var['maf']):.3f}", "ok"))
        if var.get("consequence"):
            items.append((L("SKUTEK", "CONSEQUENCE"), str(var["consequence"])[:18], "ok"))
        self._oligo_kv(c, items)
        fitwrap(ctk.CTkLabel(c, text=res["context"], font=_font(12, mono=True), text_color=INK,
                             anchor="w", justify="left", wraplength=300)).pack(
            fill="x", padx=16, pady=(4, 8))

        arms = (res["assays"] or {}).get("arms")
        if arms:
            c = self._snp_card(L("ARMS — dwie reakcje (po jednej na allel)",
                                 "ARMS — two reactions (one per allele)"))
            self._oligo_kv(c, [
                (L("PRODUKT", "PRODUCT"), f"{arms['product']} bp", "ok"),
                (L("NIĆ", "STRAND"), arms["strand"], "ok")])
            for al in (a0, a1):
                p = arms["primers"][al]
                mm = (L(f" · niedopasowanie: poz. {p['mm_pos']} od 3′ → {p['mm_base']}",
                        f" · mismatch: pos. {p['mm_pos']} from 3′ → {p['mm_base']}")
                      if p["mm_pos"] else L(" · bez niedopasowania", " · no mismatch"))
                ends = L(f" · koniec 3′: {p['end_match']:.0f} °C na allelu {al}, "
                         f"{p['end_other']:.0f} °C na drugim",
                         f" · 3′ end: {p['end_match']:.0f} °C on allele {al}, "
                         f"{p['end_other']:.0f} °C on the other")
                self._snp_primer_row(c, L(f"Starter dla allelu {al}",
                                          f"Primer for allele {al}"), p, mm + ends)
            self._snp_primer_row(c, L("Starter wspólny", "Common primer"), arms["common"])
            self._snp_notes(c, arms["notes"])
            ctk.CTkFrame(c, fg_color="transparent", height=6, width=4).pack(pady=(0, 4))

        tetra = (res["assays"] or {}).get("tetra")
        if tetra:
            c = self._snp_card(L("tetra-ARMS — jedna reakcja, trzy prążki",
                                 "tetra-ARMS — one reaction, three bands"))
            s = tetra["sizes"]
            ta0, ta1 = tetra["alleles"]
            self._oligo_kv(c, [
                (L("KONTROLA", "CONTROL"), f"{s['control']} bp", "ok"),
                (L(f"ALLEL {ta0}", f"ALLELE {ta0}"), f"{s[ta0]} bp", "ok"),
                (L(f"ALLEL {ta1}", f"ALLELE {ta1}"), f"{s[ta1]} bp", "ok"),
                (L("RÓŻNICA", "DIFFERENCE"), f"{abs(s[ta0] - s[ta1])} bp",
                 "ok" if abs(s[ta0] - s[ta1]) >= 30 else "warn")])
            for al in (ta0, ta1):
                p = tetra["inner"][al]
                self._snp_primer_row(
                    c, L(f"Wewnętrzny, allel {al} (nić {p['strand']})",
                         f"Inner, allele {al} (strand {p['strand']})"), p,
                    L(f" · niedopasowanie poz. {p['mm_pos']}" if p["mm_pos"] else "",
                      f" · mismatch pos. {p['mm_pos']}" if p["mm_pos"] else ""))
            for k, lab_ in (("F", L("Zewnętrzny F", "Outer F")),
                            ("R", L("Zewnętrzny R", "Outer R"))):
                self._snp_primer_row(c, lab_, tetra["outer"][k])
            self._snp_notes(c, tetra["notes"])
            ctk.CTkFrame(c, fg_color="transparent", height=6, width=4).pack(pady=(0, 4))

        hrm = (res["assays"] or {}).get("hrm")
        if hrm:
            c = self._snp_card(L("HRM — genotyp z krzywej topnienia",
                                 "HRM — genotype from the melt curve"))
            tm = hrm["tm"]
            dtm = hrm["dtm"]
            self._oligo_kv(c, [
                (L("AMPLIKON", "AMPLICON"), f"{hrm['product']} bp", "ok"),
                (L("SNP W AMPLIKONIE", "SNP IN AMPLICON"), f"{hrm['snp_offset']} nt", "ok"),
                (L(f"TM {a0}", f"TM {a0}"), f"{tm[a0]:.1f} °C" if tm.get(a0) else "—", "ok"),
                (L(f"TM {a1}", f"TM {a1}"), f"{tm[a1]:.1f} °C" if tm.get(a1) else "—", "ok"),
                (L("ΔTM HOMOZYGOT", "ΔTM HOMOZYGOTES"),
                 f"{dtm:.2f} °C" if dtm is not None else "—",
                 "ok" if (dtm or 0) >= 0.4 else "warn")])
            self._snp_primer_row(c, L("Starter F", "Forward primer"), hrm["F"])
            self._snp_primer_row(c, L("Starter R", "Reverse primer"), hrm["R"])
            self._snp_notes(c, hrm["notes"])
            ctk.CTkFrame(c, fg_color="transparent", height=6, width=4).pack(pady=(0, 4))

        if res["errors"]:
            c = self._snp_card(L("Oznaczenia, których nie udało się zaprojektować",
                                 "Assays that could not be designed"), border=BAD)
            names = {"arms": "ARMS", "tetra": "tetra-ARMS", "hrm": "HRM"}
            self._snp_notes(c, [f"{names.get(k, k)}: {v}" for k, v in res["errors"].items()],
                            col=BAD)
            ctk.CTkFrame(c, fg_color="transparent", height=6, width=4).pack(pady=(0, 4))
        fitwrap(ctk.CTkLabel(self.snp_out, text=L(
            "Starter allelospecyficzny ma koniec 3′ na SNP i celowe drugie niedopasowanie "
            "blisko końca — samo niedopasowanie terminalne bywa wydłużane [52] [54]. Różnicę "
            "alleli program mierzy trwałością końca 3′ na matrycy każdego allelu. HRM: "
            "zamiany między parami A::T i G::C dają różnicę Tm 0,8–1,4 °C, zamiany "
            "zachowujące parę (C/G, A/T) < 0,4 °C [55]. Wymagana walidacja na próbkach "
            "o znanym genotypie.",
            "An allele-specific primer ends at the SNP and carries a deliberate second "
            "mismatch near the 3′ end — a terminal mismatch alone is often extended [52] [54]. "
            "The program measures allele discrimination by the stability of the 3′ end on each "
            "allele's template. HRM: exchanges between A::T and G::C pairs give a Tm difference "
            "of 0.8–1.4 °C, exchanges preserving the pair (C/G, A/T) < 0.4 °C [55]. Validation "
            "on samples of known genotype is required."),
            font=_font(11), text_color=MUTED, anchor="w", justify="left",
            wraplength=300)).pack(fill="x", padx=16, pady=(4, 10))

    # ── strona „Metylacja” ───────────────────────────────────────────────────
    METH_KINDS = {"BSP (sekwencjonowanie)": "bsp", "MSP (dwie pary)": "msp",
                  "MS-HRM (krzywa topnienia)": "mshrm"}
    METH_EXAMPLE = ("GACCTTGTGTGTAGTATTGCCTGAGACCTTGTTTATATGTGCTGGTGTCTTTGATGCCATGCAATGTGGTTGAAATACCTACCCACCCATGGGTTGAGGAAGATACCATT"
                    "GAACTTTACCACTTTGTTGGAGTGGACCCTCCCAAGAATAAGGCCAGTGGAATGCTGCTCCTGACCTGCTGTTGGATTGGCAGTTTAGGAGACTCTTCAGCCTCCTTGTG"
                    "GTCAACATGGATGATTGTGTGTATCCTTGCTGGACTGCATAGCATTGTCAACTGTAGGTCAGGGGTGACTGACAATGTATCTCGAGCTCTAGGGCGGGGAGCGAGGGAAC"
                    "GGGCAACCCCTTGCTACTGCCGGACCCCCGGATTCCGGGTCCCGCTGACCGTAGGATACTCTGAAAGGAAGTTCCGCCAGATGGTCTGGCGCCCGCACGTCGCAGGTTGG"
                    "TTCCGGCCGGACAGCAGCGTAACTTGGGGGGCGTGTGACCAGCCGGGCTACACGCCTGTCCCCCACCTTCAGGCAGTGATAGTATCCCCCCCACCTTTGCTGTCGTGTCC"
                    "GCGCCTGTCCCGCACAAGGGACCAGTCTGGGAGCCTCAAACGTTTGGGGGGCTCCCACACGGGGTGAGCCCACCGAAAGGGGATAGGGACAAATGGCCCCTGCCCGGTAG"
                    "GGACGAGTTGCCTCCTCCACGGTCCCGTCGGAGGGGCCCATTTCTTGGGATTGTGTGAGTGGCCTGAGTTGTCTCTGGTGTCCTATCAGATGTGGCAATGTGGAGATTTC"
                    "TGTTGTCCCTCTCAGCTGCTGTAAGGCTAGCCAGAACCATGCAGGGTTCAGGGGAATGAGAGATATTTTTGACCTGGTAGCTCTGACTGCTACAATCTACCCCCAGTGTG"
                    "AATTTGTCATTTTGGGTGCTCCTGTTGTTGCTACCAGTTAGCCACTCCCATGCACTGTGAGTCTGCTTGAACAGTTGCTGAGAGTTGCTGTTGATTACATGGCTTGGTCC"
                    "TATGCTGATG")
    METH_STRAND = {"Nić górna": "top", "Nić dolna": "bottom"}

    def _page_methyl(self, p):
        p.grid_columnconfigure(0, weight=2, uniform="m")
        p.grid_columnconfigure(1, weight=3, uniform="m")
        p.grid_rowconfigure(1, weight=1)
        hdr = ctk.CTkFrame(p, fg_color="transparent")
        hdr.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        ctk.CTkLabel(hdr, text="Metylacja", font=_font(24, "bold"),
                     text_color=INK).pack(side="left")
        left = ctk.CTkScrollableFrame(p, fg_color="transparent")
        left.grid(row=1, column=0, sticky="nsew", padx=(0, 12))

        c = Card(left, "1. Sekwencja (przed konwersją)",
                 "Wklej odcinek genomowy — promotor albo wyspę CpG, co najmniej 120 nt. "
                 "Konwersję wodorosiarczynem program liczy sam; po niej obie nici przestają "
                 "być komplementarne, więc wybiera się jedną.")
        c.pack(fill="x", pady=(0, 12))
        self.meth_seq = ctk.CTkTextbox(c, height=92, font=_font(12, mono=True), corner_radius=10,
                                       border_width=1, border_color=LINE, fg_color=CARD2,
                                       wrap="char")
        self.meth_seq.pack(fill="x", padx=18, pady=(12, 8))
        row = ctk.CTkFrame(c, fg_color="transparent")
        row.pack(fill="x", padx=18, pady=(2, 16))
        ghost_button(row, "Przykład", self._meth_example, width=100).pack(side="left", padx=8)
        ghost_button(row, "Wyczyść", self._meth_clear, width=90).pack(side="left")

        c = Card(left, "2. Oznaczenia")
        c.pack(fill="x", pady=(0, 12))
        self.meth_kind = {}
        for i, (lab_, key) in enumerate(self.METH_KINDS.items()):
            b = ctk.CTkCheckBox(c, text=lab_, font=_font(12), checkbox_width=20,
                                checkbox_height=20)
            if key in ("bsp", "msp"):
                b.select()
            b.pack(anchor="w", padx=18, pady=(10 if i == 0 else 4, 4 if i < 2 else 14))
            self.meth_kind[key] = b

        c = Card(left, "3. Ustawienia")
        c.pack(fill="x", pady=(0, 12))
        ctk.CTkLabel(c, text="Nić", font=_font(11), text_color=MUTED, anchor="w").pack(
            fill="x", padx=18, pady=(10, 2))
        self.meth_strand = PillSeg(c, values=list(self.METH_STRAND))
        self.meth_strand.set("Nić górna")
        self.meth_strand.pack(anchor="w", padx=18, pady=(0, 8))
        g = ctk.CTkFrame(c, fg_color="transparent")
        g.pack(fill="x", padx=18, pady=(2, 14))
        self.meth_lim = {}
        for i, (key, lab_, dv) in enumerate((("bsp", "Amplikon BSP (bp)", methyl.BSP_AMP),
                                             ("msp", "Amplikon MSP (bp)", methyl.MSP_AMP),
                                             ("mshrm", "Amplikon MS-HRM (bp)",
                                              methyl.HRM_AMP))):
            ctk.CTkLabel(g, text=lab_, font=_font(11), text_color=MUTED, anchor="w").grid(
                row=2 * i, column=0, columnspan=3, sticky="w", pady=(6 if i else 0, 2))
            e1 = ctk.CTkEntry(g, width=66, height=30)
            e1.insert(0, str(dv[0]))
            e1.grid(row=2 * i + 1, column=0, sticky="w")
            ctk.CTkLabel(g, text="–", font=_font(12), text_color=MUTED).grid(
                row=2 * i + 1, column=1, padx=6)
            e2 = ctk.CTkEntry(g, width=66, height=30)
            e2.insert(0, str(dv[1]))
            e2.grid(row=2 * i + 1, column=2, sticky="w")
            self.meth_lim[key] = (e1, e2)

        cons, right = self._tool_right(p, "methyl")
        self.meth_msg = fitwrap(ctk.CTkLabel(
            cons, text="Wklej sekwencję i kliknij „Projektuj”.", font=_font(12),
            text_color=MUTED, anchor="w", justify="left", wraplength=300))
        self.meth_msg.pack(fill="x", padx=18, pady=(4, 4))
        self._tool_actions(cons, "methyl", "Projektuj", self._meth_run)
        self._tool_register("methyl", self._meth_collect, self._meth_apply,
                            self._meth_run, self._meth_label)
        self.meth_out = ctk.CTkScrollableFrame(right, fg_color="transparent")
        self.meth_out.pack(fill="both", expand=True, padx=8, pady=(0, 10))

    def _meth_example(self):
        self.meth_seq.delete("1.0", "end")
        self.meth_seq.insert("1.0", self.METH_EXAMPLE)

    def _meth_clear(self):
        self.meth_seq.delete("1.0", "end")

    def _meth_collect(self):
        """The input and the settings of the methylation — just enough to repeat the
        same analysis."""
        return ({"text": self.meth_seq.get("1.0", "end").strip()},
                {"kinds": [k for k, b in self.meth_kind.items() if b.get()],
                 "strand": self.METH_STRAND.get(self.meth_strand.get(), "top"),
                 "limits": {k: [e1.get().strip(), e2.get().strip()]
                            for k, (e1, e2) in self.meth_lim.items()},
                 "lab": self._oligo_lab()})

    def _meth_apply(self, inp, settings):
        s = settings or {}
        self._set_text(self.meth_seq, (inp or {}).get("text", ""))
        kinds = set(s.get("kinds") or [])
        for k, b in self.meth_kind.items():
            self._set_check(b, k in kinds)
        self._set_seg(self.meth_strand, self.METH_STRAND, s.get("strand"), "top")
        for k, (e1, e2) in self.meth_lim.items():
            lim = (s.get("limits") or {}).get(k) or []
            if len(lim) == 2:
                self._set_entry(e1, lim[0])
                self._set_entry(e2, lim[1])
        self._apply_lab(s.get("lab"))

    def _meth_label(self):
        try:
            return methyl.clean(self.meth_seq.get("1.0", "end"))[:12]
        except (AttributeError, tk.TclError):
            return ""

    def _meth_run(self):
        if getattr(self, "_meth_busy", False):
            return
        text = self.meth_seq.get("1.0", "end").strip()
        if not text:
            self.meth_msg.configure(text=L("Wklej sekwencję genomową (przed konwersją).",
                                           "Paste a genomic sequence (before conversion)."),
                                    text_color=BAD)
            return
        kinds = [k for k, b in self.meth_kind.items() if b.get()]
        if not kinds:
            self.meth_msg.configure(text=L("Zaznacz co najmniej jedno oznaczenie.",
                                           "Select at least one assay."), text_color=BAD)
            return
        lim = {}
        for key, (e1, e2) in self.meth_lim.items():
            try:
                lo, hi = int(e1.get().strip()), int(e2.get().strip())
            except ValueError:
                self.meth_msg.configure(text=L("Zakresy długości: podaj liczby.",
                                               "Size ranges: enter numbers."), text_color=BAD)
                return
            if lo < 50 or hi <= lo:
                self.meth_msg.configure(text=L("Zakresy długości: min ≥ 50 i min < max.",
                                               "Size ranges: min ≥ 50 and min < max."),
                                        text_color=BAD)
                return
            lim[key] = (lo, hi)
        opts = {"kinds": kinds, "strand": self.METH_STRAND.get(self.meth_strand.get(), "top"),
                "bsp_amp": lim["bsp"], "msp_amp": lim["msp"], "hrm_amp": lim["mshrm"]}
        lab = self._oligo_lab()
        self._meth_busy = True
        gen = self._tool_started("methyl")
        self.meth_msg.configure(text=L("Projektuję…", "Designing…"), text_color=MUTED)

        def work():
            try:
                res = self.bridge.methyl(text, lab, opts)
                if self._tool_live("methyl", gen):
                    self.q.put(("methyl_done", res))
            except Exception as e:                           # noqa: BLE001
                if self._tool_live("methyl", gen):
                    self.q.put(("methyl_error", f"{type(e).__name__}: {e}"))
        threading.Thread(target=work, daemon=True).start()

    def _on_methyl_error(self, msg):
        self._meth_busy = False
        self._tool_running("methyl", False)
        self._tool_cancel_cmp()
        msg = msg.split(": ", 1)[1] if msg.startswith(("ValueError: ", "RuntimeError: ")) else msg
        self.meth_msg.configure(text=tr(msg), text_color=BAD)

    def _on_methyl_done(self, res):
        self._meth_busy = False
        self._tool_running("methyl", False)
        self._tool_show("methyl", "methyl", lambda: self._meth_render(res), res)

    def _meth_card(self, title, border=LINE):
        c = ctk.CTkFrame(self.meth_out, fg_color=CARD, corner_radius=12, border_width=1,
                         border_color=border)
        c.pack(fill="x", pady=(0, 10), padx=4)
        ctk.CTkLabel(c, text=title, font=_font(13, "bold"), text_color=INK, anchor="w").pack(
            fill="x", padx=16, pady=(10, 2))
        return c

    def _meth_pair(self, parent, pair, cpg_label=True):
        self._oligo_kv(parent, [
            (L("PRODUKT", "PRODUCT"), f"{pair['product']} bp", "ok"),
            (L("CpG W AMPLIKONIE", "CpG IN AMPLICON"), str(pair.get("cpg", "—")),
             "ok" if (pair.get("cpg") or 0) >= 2 else "warn")])
        for k, lab_ in (("F", L("Starter F", "Forward primer")),
                        ("R", L("Starter R", "Reverse primer"))):
            p = pair[k]
            extra = ""
            if "cpg" in p:
                extra = L(f" · CpG: {p['cpg']}" + (" (koniec 3′)" if p.get("cpg_end") else ""),
                          f" · CpG: {p['cpg']}" + (" (3′ end)" if p.get("cpg_end") else ""))
                extra += L(f" · koniec 3′: {p['end_match']:.0f} °C na własnej matrycy, "
                           f"{p['end_other']:.0f} °C na drugiej",
                           f" · 3′ end: {p['end_match']:.0f} °C on its own template, "
                           f"{p['end_other']:.0f} °C on the other")
            elif "conv_c" in p:
                extra = L(f" · zamienionych C: {p['conv_c']}"
                          + (", w tym przy końcu 3′" if p.get("conv_c_end") else ""),
                          f" · converted C: {p['conv_c']}"
                          + (", incl. near the 3′ end" if p.get("conv_c_end") else ""))
            self._snp_primer_row(parent, lab_, p, extra)

    def _meth_render(self, res):
        for w in self.meth_out.winfo_children():
            w.destroy()
        n_err = len(res["errors"])
        self.meth_msg.configure(
            text=L(f"{res['name'] or 'sekwencja'} · {res['length']} nt · CpG: {res['cpg']}",
                   f"{res['name'] or 'sequence'} · {res['length']} nt · CpG: {res['cpg']}"),
            text_color=WARN if n_err else OK)
        c = self._meth_card(L("Sekwencja i konwersja", "Sequence and conversion"))
        isl = res["islands"]
        self._oligo_kv(c, [
            (L("DŁUGOŚĆ", "LENGTH"), f"{res['length']} nt", "ok"),
            ("CpG", str(res["cpg"]), "ok" if res["cpg"] >= 4 else "warn"),
            (L("WYSPY CpG", "CpG ISLANDS"), str(len(isl)), "ok" if isl else "warn"),
            (L("NIĆ", "STRAND"), L("górna", "top") if res["strand"] == "top"
             else L("dolna", "bottom"), "ok")])
        for h in isl[:3]:
            fitwrap(ctk.CTkLabel(
                c, text=L(f"wyspa CpG: {h['start'] + 1}–{h['end']} ({h['len']} nt) · "
                          f"GC {h['gc']:.0f} % · CpG obs/exp {h['oe']:.2f} · CpG {h['cpg']}",
                          f"CpG island: {h['start'] + 1}–{h['end']} ({h['len']} nt) · "
                          f"GC {h['gc']:.0f} % · CpG obs/exp {h['oe']:.2f} · CpG {h['cpg']}"),
                font=_font(11), text_color=MUTED, anchor="w", justify="left",
                wraplength=300)).pack(fill="x", padx=16, pady=(2, 0))
        for key, lab_ in (("M", L("po konwersji, matryca zmetylowana",
                                  "after conversion, methylated template")),
                          ("U", L("po konwersji, niezmetylowana",
                                  "after conversion, unmethylated"))):
            ctk.CTkLabel(c, text=lab_, font=_font(10, "bold"), text_color=MUTED,
                         anchor="w").pack(fill="x", padx=16, pady=(6, 0))
            fitwrap(ctk.CTkLabel(c, text=f"…{res['converted'][key]}…"
                                 if res["converted"].get("from", 1) > 1
                                 else res["converted"][key] + "…",
                                 font=_font(11, mono=True), text_color=INK, anchor="w",
                                 justify="left", wraplength=300)).pack(fill="x", padx=16)
        ctk.CTkFrame(c, fg_color="transparent", height=6, width=4).pack(pady=(0, 4))

        bsp = (res["assays"] or {}).get("bsp")
        if bsp:
            c = self._meth_card(L("BSP — sekwencjonowanie po konwersji",
                                  "BSP — sequencing after conversion"))
            self._meth_pair(c, bsp)
            self._snp_notes(c, bsp["notes"])
            ctk.CTkFrame(c, fg_color="transparent", height=6, width=4).pack(pady=(0, 4))

        msp = (res["assays"] or {}).get("msp")
        if msp:
            c = self._meth_card(L("MSP — para dla matrycy zmetylowanej i niezmetylowanej",
                                  "MSP — one pair for methylated, one for unmethylated"))
            for key, lab_ in (("M", L("Para M (zmetylowana)", "Pair M (methylated)")),
                              ("U", L("Para U (niezmetylowana)", "Pair U (unmethylated)"))):
                ctk.CTkLabel(c, text=lab_, font=_font(12, "bold"), text_color=BRAND_LIGHT,
                             anchor="w").pack(fill="x", padx=16, pady=(8, 0))
                self._meth_pair(c, msp["pairs"][key])
            self._snp_notes(c, msp["notes"])
            ctk.CTkFrame(c, fg_color="transparent", height=6, width=4).pack(pady=(0, 4))

        hrm = (res["assays"] or {}).get("mshrm")
        if hrm:
            c = self._meth_card(L("MS-HRM — poziom metylacji z krzywej topnienia",
                                  "MS-HRM — methylation level from the melt curve"))
            tm, dtm = hrm["tm"], hrm["dtm"]
            self._oligo_kv(c, [
                (L("AMPLIKON", "AMPLICON"), f"{hrm['product']} bp", "ok"),
                (L("CpG", "CpG"), str(hrm["cpg"]), "ok" if hrm["cpg"] >= 2 else "warn"),
                (L("TM ZMETYLOWANY", "TM METHYLATED"),
                 f"{tm['M']:.1f} °C" if tm.get("M") else "—", "ok"),
                (L("TM NIEZMETYLOWANY", "TM UNMETHYLATED"),
                 f"{tm['U']:.1f} °C" if tm.get("U") else "—", "ok"),
                (L("ΔTM", "ΔTM"), f"{dtm:.2f} °C" if dtm is not None else "—",
                 "ok" if (dtm or 0) >= 1.0 else "warn")])
            for k, lab_ in (("F", L("Starter F", "Forward primer")),
                            ("R", L("Starter R", "Reverse primer"))):
                self._snp_primer_row(c, lab_, hrm[k])
            self._snp_notes(c, hrm["notes"])
            ctk.CTkFrame(c, fg_color="transparent", height=6, width=4).pack(pady=(0, 4))

        if res["errors"]:
            c = self._meth_card(L("Oznaczenia, których nie udało się zaprojektować",
                                  "Assays that could not be designed"), border=BAD)
            names = {"bsp": "BSP", "msp": "MSP", "mshrm": "MS-HRM"}
            self._snp_notes(c, [f"{names.get(k, k)}: {v}" for k, v in res["errors"].items()],
                            col=BAD)
            ctk.CTkFrame(c, fg_color="transparent", height=6, width=4).pack(pady=(0, 4))
        fitwrap(ctk.CTkLabel(self.meth_out, text=L(
            "Wodorosiarczyn zamienia cytozyny niezmetylowane na uracyl (czytany jako T), "
            "a 5-metylocytozyny zostawia [57] [58]. Startery BSP nie zawierają CpG, więc "
            "amplifikują obie matryce tak samo; startery MSP zawierają CpG i są dobierane tak, "
            "by koniec 3′ trzymał się tylko własnej matrycy. MS-HRM porównuje krzywą topnienia "
            "próbki z krzywymi wzorców o znanym stosunku M:U [60]. Progi wysp CpG to "
            "ustawienie programu, nie norma [61].",
            "Bisulfite converts unmethylated cytosines to uracil (read as T) and leaves "
            "5-methylcytosines [57] [58]. BSP primers contain no CpG, so they amplify both "
            "templates equally; MSP primers contain CpG and are chosen so that the 3′ end "
            "holds only on its own template. MS-HRM compares the sample's melt curve with "
            "curves of standards with a known M:U ratio [60]. The CpG-island thresholds are a "
            "program setting, not a standard [61]."),
            font=_font(11), text_color=MUTED, anchor="w", justify="left",
            wraplength=300)).pack(fill="x", padx=16, pady=(4, 10))

    # ── strona „dPCR” ────────────────────────────────────────────────────────
    def _page_dpcr(self, p):
        p.grid_columnconfigure(0, weight=2, uniform="d")
        p.grid_columnconfigure(1, weight=3, uniform="d")
        p.grid_rowconfigure(1, weight=1)
        hdr = ctk.CTkFrame(p, fg_color="transparent")
        hdr.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        ctk.CTkLabel(hdr, text="dPCR", font=_font(24, "bold"), text_color=INK).pack(side="left")
        left = ctk.CTkScrollableFrame(p, fg_color="transparent")
        left.grid(row=1, column=0, sticky="nsew", padx=(0, 12))

        c = Card(left, "1. Aparat", "Objętość partycji i liczba partycji — weź je z instrukcji "
                                    "swojego aparatu; program nie zna parametrów urządzeń.")
        c.pack(fill="x", pady=(0, 12))
        g = ctk.CTkFrame(c, fg_color="transparent")
        g.pack(fill="x", padx=18, pady=(10, 14))
        g.grid_columnconfigure(1, weight=1)
        self.dp = {}
        for i, (key, lab_, dv) in enumerate((
                ("partition_nl", "Objętość partycji (nL)", f"{dpcr.DEFAULT_PARTITION_NL:g}"),
                ("partitions", "Partycje analizowane", str(dpcr.DEFAULT_PARTITIONS)))):
            ctk.CTkLabel(g, text=lab_, font=_font(11), text_color=MUTED, anchor="w").grid(
                row=i, column=0, sticky="w", pady=3)
            e = ctk.CTkEntry(g, width=110, height=30)
            e.insert(0, dv)
            e.grid(row=i, column=1, sticky="e", pady=3)
            self.dp[key] = e

        c = Card(left, "2. Policz stężenie", "Z liczby partycji dodatnich: λ = −ln(1 − p), "
                                             "stężenie = λ / objętość partycji.")
        c.pack(fill="x", pady=(0, 12))
        g = ctk.CTkFrame(c, fg_color="transparent")
        g.pack(fill="x", padx=18, pady=(10, 8))
        g.grid_columnconfigure(1, weight=1)
        for i, (key, lab_, dv) in enumerate((
                ("positives", "Partycje dodatnie", "4800"),
                ("dilution", "Rozcieńczenie próbki (×)", "1"),
                ("sample_ul", "Próbka w reakcji (µL, opcjonalnie)", ""))):
            ctk.CTkLabel(g, text=lab_, font=_font(11), text_color=MUTED, anchor="w").grid(
                row=i, column=0, sticky="w", pady=3)
            e = ctk.CTkEntry(g, width=110, height=30)
            if dv:
                e.insert(0, dv)
            e.grid(row=i, column=1, sticky="e", pady=3)
            self.dp[key] = e
        self._tool_btn("dpcr", primary_button(c, "Policz", self._dpcr_calc, width=130)).pack(
            anchor="w", padx=18, pady=(4, 16))

        c = Card(left, "3. Zaplanuj rozcieńczenie", "Jeśli znasz przybliżone stężenie próbki, "
                                                    "program poda, które rozcieńczenie trafia "
                                                    "w zakres o najmniejszej niepewności.")
        c.pack(fill="x", pady=(0, 12))
        g = ctk.CTkFrame(c, fg_color="transparent")
        g.pack(fill="x", padx=18, pady=(10, 8))
        g.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(g, text="Spodziewane stężenie (kopie/µL)", font=_font(11),
                     text_color=MUTED, anchor="w").grid(row=0, column=0, sticky="w", pady=3)
        e = ctk.CTkEntry(g, width=110, height=30)
        e.insert(0, "50000")
        e.grid(row=0, column=1, sticky="e", pady=3)
        self.dp["expected"] = e
        ctk.CTkLabel(g, text="Próbka w reakcji (µL)", font=_font(11), text_color=MUTED,
                     anchor="w").grid(row=1, column=0, sticky="w", pady=3)
        e = ctk.CTkEntry(g, width=110, height=30)
        e.insert(0, "1")
        e.grid(row=1, column=1, sticky="e", pady=3)
        self.dp["plan_sample"] = e
        self._tool_btn("dpcr", primary_button(c, "Zaplanuj", self._dpcr_plan,
                                              width=130)).pack(anchor="w", padx=18,
                                                               pady=(4, 16))

        c = Card(left, "4. Trawienie DNA genomowego",
                 "Wklej sekwencję amplikonu — program pokaże enzymy, które NIE tną w środku "
                 "(takim enzymem trawi się DNA genomowe przed dPCR).")
        c.pack(fill="x", pady=(0, 12))
        self.dp_amp = ctk.CTkTextbox(c, height=70, font=_font(12, mono=True), corner_radius=10,
                                     border_width=1, border_color=LINE, fg_color=CARD2,
                                     wrap="char")
        self.dp_amp.pack(fill="x", padx=18, pady=(10, 8))
        self._tool_btn("dpcr_bio", primary_button(c, "Sprawdź enzymy", self._dpcr_digest,
                                                  width=150)).pack(anchor="w", padx=18,
                                                                   pady=(2, 16))

        _cons, right = self._tool_right(p, "dpcr", console=False)
        self.dpcr_msg = fitwrap(ctk.CTkLabel(
            right, text="Podaj dane aparatu i kliknij „Policz”.", font=_font(12),
            text_color=MUTED, anchor="w", justify="left", wraplength=300))
        self.dpcr_msg.pack(fill="x", padx=18, pady=(4, 4))
        self._tool_register("dpcr", self._dpcr_collect, self._dpcr_apply,
                            self._dpcr_recompute, self._dpcr_label)
        self.dpcr_out = ctk.CTkScrollableFrame(right, fg_color="transparent")
        self.dpcr_out.pack(fill="both", expand=True, padx=8, pady=(0, 10))

    #: the numbers that belong to one particular computation (the instrument data are in the settings)
    DPCR_FIELDS = ("positives", "dilution", "sample_ul", "expected", "plan_sample")

    def _dpcr_collect(self):
        """The input and the settings of the dPCR: which computation, its numbers and
        the instrument data."""
        inp = {"kind": getattr(self, "_dpcr_kind", "conc"),
               "amplicon": self.dp_amp.get("1.0", "end").strip()}
        for k in self.DPCR_FIELDS:
            inp[k] = self.dp[k].get().strip()
        return inp, {"partition_nl": self.dp["partition_nl"].get().strip(),
                     "partitions": self.dp["partitions"].get().strip()}

    def _dpcr_apply(self, inp, settings):
        inp, s = inp or {}, settings or {}
        for k in self.DPCR_FIELDS:
            self._set_entry(self.dp.get(k), inp.get(k, ""))
        self._set_text(self.dp_amp, inp.get("amplicon", ""))
        for k in ("partition_nl", "partitions"):
            self._set_entry(self.dp.get(k), s.get(k, ""))
        self._dpcr_kind = inp.get("kind") or "conc"

    def _dpcr_label(self):
        """The file name says which of the three computations has been saved."""
        return {"plan": "plan", "digest": "digest"}.get(
            getattr(self, "_dpcr_kind", "conc"), "concentration")

    def _dpcr_recompute(self):
        kind = getattr(self, "_dpcr_kind", "conc")
        {"plan": self._dpcr_plan, "digest": self._dpcr_digest}.get(kind, self._dpcr_calc)()

    def _dpcr_done(self, kind, res, render):
        """The shared ending of all three dPCR computations."""
        self._dpcr_kind = kind
        self._tool_show("dpcr", "dpcr", render, res)

    def _dpcr_num(self, key, default=None, integer=False):
        txt = self.dp[key].get().strip().replace(",", ".").replace(" ", "")
        if not txt:
            return default
        v = float(txt)
        return int(round(v)) if integer else v

    def _dpcr_card(self, title, border=LINE):
        c = ctk.CTkFrame(self.dpcr_out, fg_color=CARD, corner_radius=12, border_width=1,
                         border_color=border)
        c.pack(fill="x", pady=(0, 10), padx=4)
        ctk.CTkLabel(c, text=title, font=_font(13, "bold"), text_color=INK, anchor="w").pack(
            fill="x", padx=16, pady=(10, 2))
        return c

    def _dpcr_clear(self):
        for w in self.dpcr_out.winfo_children():
            w.destroy()

    def _dpcr_calc(self):
        try:
            res = dpcr.concentration(
                self._dpcr_num("positives", 0, True), self._dpcr_num("partitions", 0, True),
                self._dpcr_num("partition_nl", dpcr.DEFAULT_PARTITION_NL),
                self._dpcr_num("dilution", 1.0) or 1.0, self._dpcr_num("sample_ul"))
        except ValueError as e:
            self.dpcr_msg.configure(text=tr(str(e)) if str(e) else L(
                "Sprawdź wpisane liczby.", "Check the numbers you entered."), text_color=BAD)
            self._tool_cancel_cmp()
            return
        self._dpcr_done("conc", res, lambda: self._dpcr_render_conc(res))

    def _dpcr_render_conc(self, res):
        self._dpcr_clear()
        sat = res["copies_per_ul"] is None
        self.dpcr_msg.configure(
            text=L(f"{res['positives']} z {res['partitions']} partycji dodatnich "
                   f"({100 * res['fraction']:.1f} %)",
                   f"{res['positives']} of {res['partitions']} partitions positive "
                   f"({100 * res['fraction']:.1f} %)"),
            text_color=BAD if sat else OK)
        c = self._dpcr_card(L("Stężenie", "Concentration"), BAD if sat else LINE)
        ci = res["ci"]
        items = [(L("λ (KOPIE/PARTYCJĘ)", "λ (COPIES/PARTITION)"),
                  "—" if res["lambda"] is None else f"{res['lambda']:.3f}",
                  "ok" if res["lambda"] and dpcr.LAMBDA_GOOD[0] <= res["lambda"]
                  <= dpcr.LAMBDA_GOOD[1] else "warn"),
                 (L("KOPIE/µL W REAKCJI", "COPIES/µL IN REACTION"),
                  "—" if sat else f"{res['copies_per_ul']:,.1f}".replace(",", " "), "ok"),
                 (L("95 % CI", "95 % CI"),
                  "—" if ci[1] is None and not sat else
                  (f"≤ {ci[1]:,.1f}".replace(",", " ") if res["lambda"] is None or
                   res["positives"] == 0 else
                   f"{ci[0]:,.1f} – {ci[1]:,.1f}".replace(",", " ")), "ok"),
                 ("CV", "—" if res["cv"] is None else f"{res['cv']:.1f} %",
                  "ok" if (res["cv"] or 99) < 10 else "warn")]
        if res.get("copies_per_ul_sample"):
            items.append((L("KOPIE/µL PRÓBKI", "COPIES/µL OF SAMPLE"),
                          f"{res['copies_per_ul_sample']:,.1f}".replace(",", " "), "ok"))
        if res.get("copies_in_reaction"):
            items.append((L("KOPIE W REAKCJI", "COPIES IN REACTION"),
                          f"{res['copies_in_reaction']:,.0f}".replace(",", " "), "ok"))
        self._oligo_kv(c, items)
        self._snp_notes(c, res["notes"])
        ctk.CTkFrame(c, fg_color="transparent", height=6, width=4).pack(pady=(0, 4))

    def _dpcr_plan(self):
        try:
            res = dpcr.plan(self._dpcr_num("expected", 0.0),
                               self._dpcr_num("partitions", 0, True),
                               self._dpcr_num("partition_nl", dpcr.DEFAULT_PARTITION_NL),
                               self._dpcr_num("plan_sample", 1.0) or 1.0)
        except ValueError as e:
            self.dpcr_msg.configure(text=tr(str(e)) if str(e) else L(
                "Sprawdź wpisane liczby.", "Check the numbers you entered."), text_color=BAD)
            self._tool_cancel_cmp()
            return
        self._dpcr_done("plan", res, lambda: self._dpcr_render_plan(res))

    def _dpcr_render_plan(self, res):
        self._dpcr_clear()
        self.dpcr_msg.configure(
            text=L(f"λ bez rozcieńczenia: {res['lambda']:.2f} kopii na partycję",
                   f"λ without dilution: {res['lambda']:.2f} copies per partition"),
            text_color=OK)
        c = self._dpcr_card(L("Rozcieńczenia", "Dilutions"))
        hdr = ctk.CTkFrame(c, fg_color="transparent")
        hdr.pack(fill="x", padx=16, pady=(4, 0))
        for t, w in ((L("rozc.", "dil."), 60), ("λ", 70), (L("dodatnie", "positives"), 90),
                     ("CV", 70)):
            ctk.CTkLabel(hdr, text=t, font=_font(10, "bold"), text_color=MUTED,
                         width=w, anchor="w").pack(side="left")
        for r in res["rows"]:
            rw = ctk.CTkFrame(c, fg_color="transparent")
            rw.pack(fill="x", padx=16)
            col = OK if r["in_range"] else MUTED
            if res["best"] and r["dilution"] == res["best"]["dilution"]:
                col = BRAND_LIGHT
            for t, w in ((f"{r['dilution']}×", 60), (f"{r['lambda']:.2f}", 70),
                         (f"{r['positives']}", 90), (f"{r['cv']:.1f} %", 70)):
                ctk.CTkLabel(rw, text=t, font=_font(11, mono=True), text_color=col,
                             width=w, anchor="w").pack(side="left")
        self._snp_notes(c, res["notes"])
        ctk.CTkFrame(c, fg_color="transparent", height=6, width=4).pack(pady=(0, 4))

    def _dpcr_digest(self):
        try:
            res = dpcr.digest_options(self.dp_amp.get("1.0", "end"))
        except ValueError as e:
            self.dpcr_msg.configure(text=tr(str(e)), text_color=BAD)
            self._tool_cancel_cmp()
            return
        except ImportError:
            self.dpcr_msg.configure(text=L(
                "Dobór enzymu wymaga części obliczeniowej (Biopython) — strona „Środowisko”.",
                "Choosing an enzyme needs the computing part (Biopython) — “Environment” page."),
                text_color=BAD)
            self._tool_cancel_cmp()
            return
        self._dpcr_done("digest", res, lambda: self._dpcr_render_digest(res))

    def _dpcr_render_digest(self, res):
        self._dpcr_clear()
        self.dpcr_msg.configure(
            text=L(f"amplikon {res['length']} bp · enzymy bez cięcia: {len(res['safe'])}",
                   f"amplicon {res['length']} bp · enzymes that do not cut: {len(res['safe'])}"),
            text_color=OK if res["safe"] else BAD)
        c = self._dpcr_card(L("Enzymy, które NIE tną w amplikonie",
                              "Enzymes that do NOT cut inside the amplicon"))
        txt = "  ".join(f"{x['name']} ({x['site']})" for x in res["safe"]) or L(
            "— brak w sprawdzanej liście", "— none in the checked list")
        fitwrap(ctk.CTkLabel(c, text=txt, font=_font(11, mono=True), text_color=INK, anchor="w",
                             justify="left", wraplength=300)).pack(fill="x", padx=16, pady=(2, 6))
        if res["cutting"]:
            ctk.CTkLabel(c, text=L("Tną w amplikonie (nie używaj):",
                                   "Cut inside the amplicon (do not use):"),
                         font=_font(11, "bold"), text_color=MUTED, anchor="w").pack(
                fill="x", padx=16, pady=(4, 0))
            txt = "  ".join(f"{x['name']} ×{x['n']}" for x in res["cutting"])
            fitwrap(ctk.CTkLabel(c, text=txt, font=_font(11, mono=True), text_color=BAD,
                                 anchor="w", justify="left", wraplength=300)).pack(
                fill="x", padx=16, pady=(2, 6))
        self._snp_notes(c, res["notes"])
        ctk.CTkFrame(c, fg_color="transparent", height=6, width=4).pack(pady=(0, 4))

    def _page_data(self, p):
        """The data library of this computer — **adding** organisms and downloading
        their data.

        This page chooses nothing for the tools and blocks nothing: what an
        analysis is computed on is chosen in the tool card, and a project has that
        in "Project data". Deleting and correcting what has already been added is
        in a separate window, "Manage organisms" — the page is for adding, the
        window for tidying up.
        """
        sc = ctk.CTkScrollableFrame(p, fg_color="transparent")
        sc.pack(fill="both", expand=True)
        ctk.CTkLabel(sc, text="Dane i bazy", font=_font(24, "bold"), text_color=INK).pack(
            anchor="w", pady=(0, 4))
        fitwrap(ctk.CTkLabel(
            sc, text=L("Biblioteka danych tego komputera. Tu dodajesz organizmy i pobierasz "
                       "ich dane; na czym policzy konkretna analiza, wybierasz w karcie "
                       "narzędzia, a projekt ma to w „Danych projektu”.",
                       "The data library of this computer. Here you add organisms and "
                       "download their data; what a given analysis computes on is chosen in "
                       "the tool’s card, and a project has it in “Project data”."),
            font=_font(12), text_color=MUTED, anchor="w", justify="left",
            wraplength=600)).pack(fill="x", pady=(0, 10))

        # ── 1. dodawanie organizmu ────────────────────────────────────────────
        oc = Card(sc, "1. Dodaj organizm",
                  "Z wbudowanej listy (zwierzęta, rośliny, grzyby, pierwotniaki, bakterie, "
                  "wirusy), po nazwie łacińskiej albo taxid — program znajdzie genom "
                  "referencyjny i weźmie najnowsze wydanie. Starsze wydania i własne "
                  "organizmy z plików: „Zarządzaj organizmami…”.")
        oc.pack(fill="x", pady=(0, 12))
        row = ctk.CTkFrame(oc, fg_color="transparent")
        row.pack(fill="x", padx=18, pady=(10, 4))
        self.org_combo = scroll_dropdown(ctk.CTkComboBox(row, width=360, height=34,
                                                         values=self._org_combo_values()))
        self.org_combo.set(self._org()["name"])
        self.org_combo.pack(side="left")
        self.org_btn = primary_button(row, "Wybierz organizm", self._choose_organism, width=170)
        self.org_btn.pack(side="left", padx=8)
        self.org_msg = ctk.CTkLabel(row, text="", font=_font(12), text_color=MUTED)
        self.org_msg.pack(side="left", padx=10)
        row2 = ctk.CTkFrame(oc, fg_color="transparent")
        row2.pack(fill="x", padx=18, pady=(2, 4))
        ghost_button(row2, "Dodaj ręcznie z plików…",
                     lambda: self._add_custom_organism(), width=210).pack(side="left")
        ghost_button(row2, "Zarządzaj organizmami…", self._manage_organisms,
                     width=200).pack(side="left", padx=8)
        fitwrap(ctk.CTkLabel(oc, text=L("„Dodaj ręcznie” — gdy masz własny genom z adnotacją "
                                        "albo transkryptom w plikach. „Zarządzaj” — usuwanie "
                                        "i poprawianie dodanych (wbudowanych nie da się "
                                        "zepsuć).",
                                        "“Add manually” — when you have your own genome with "
                                        "an annotation, or a transcriptome in files. "
                                        "“Manage” — removing and correcting what was added "
                                        "(the built-in list cannot be broken)."),
                             font=_font(11), text_color=MUTED, anchor="w", justify="left",
                             wraplength=560)).pack(fill="x", padx=18)
        self.org_info = ctk.CTkFrame(oc, fg_color="transparent")
        self.org_info.pack(fill="x", padx=18, pady=(8, 14))
        self._remember_org(self._org())
        self._render_org_info()
        self.after(1500, self._check_updates)
        if not self.cfg.get("local_index"):         # the release data are there, the paths are not yet
            _f = self.cfg.get("local_folder") or self._default_data()
            if os.path.isdir(_f):
                self.after(900, lambda: self._autoscan(_f, self._org_key()))

        # ── 2. pobranie danych ────────────────────────────────────────────────
        dc = Card(sc, "2. Pobierz dane tego organizmu",
                  "Transkrypty z adnotacją egzonów i (opcjonalnie) genom. Każde wydanie ma "
                  "własny folder, więc pobranie nowszego nie kasuje starszego.")
        dc.pack(fill="x", pady=(0, 12))
        lo = ctk.CTkFrame(dc, fg_color="transparent")
        lo.pack(fill="x", padx=18, pady=(10, 4))
        self.src_local = lo                       # the name used by older code
        ctk.CTkLabel(lo, text="Folder z danymi (indeks RefSeq, pliki GenBank/FASTA, bazy BLAST)",
                     font=_font(12), text_color=MUTED).pack(anchor="w")
        row = ctk.CTkFrame(lo, fg_color="transparent")
        row.pack(fill="x", pady=(2, 8))
        self.data_dir = ctk.CTkEntry(row, height=34)
        self.data_dir.insert(0, self.cfg.get("local_folder") or self._default_data())
        self.data_dir.bind("<KeyRelease>", self._mark_fields, add="+")
        self.data_dir.pack(side="left", fill="x", expand=True)
        ghost_button(row, "Wybierz folder…", self._pick_data_dir, width=140).pack(side="left",
                                                                                  padx=6)
        self.data_status = fitwrap(ctk.CTkLabel(lo, text="", font=_font(12), text_color=MUTED,
                                                anchor="w", justify="left", wraplength=300))
        self.data_found = ctk.CTkLabel(lo, text="", font=_font(12, mono=True), text_color=INK,
                                       justify="left", anchor="w")
        btns = ctk.CTkFrame(lo, fg_color="transparent")
        btns.pack(fill="x", pady=(2, 6))
        self._lo_btns = btns
        self._dl_btns = [
            primary_button(btns, "Pobierz dane do folderu programu",
                           lambda: self._prepare(download=True, folder=self._default_data()),
                           width=260),
            ghost_button(btns, "Pobierz / uzupełnij w wybranym folderze",
                         lambda: self._prepare(download=True), width=280),
            ghost_button(btns, "Zbuduj tylko z plików w folderze",
                         lambda: self._prepare(download=False), width=240)]
        self._custom_btn = primary_button(
            btns, "Zbuduj dane z plików organizmu",
            lambda: self._prepare(download=False, folder=self._default_data()), width=280)
        self.want_genome = ctk.CTkCheckBox(lo, text=self._genome_text(),
                                           fg_color=BRAND, hover_color=BRAND_H, text_color=INK)
        self.want_genome.pack(anchor="w", pady=(4, 2))
        fitwrap(ctk.CTkLabel(lo, text="Rozmiary: GenBank RNA — " + datasets.SIZES_HINT["rna_gbff"]
                                      + " · FASTA RNA — " + datasets.SIZES_HINT["rna_fna"]
                                      + ". Pobieranie można przerwać i wznowić.",
                             font=_font(11), text_color=MUTED, wraplength=560, justify="left",
                             anchor="w")).pack(fill="x", pady=(0, 10))

        # ── 3. bazy BLAST ─────────────────────────────────────────────────────
        c2 = Card(sc, "3. Bazy BLAST", "Baza RNA jest potrzebna, żeby wykluczyć produkty "
                                       "na innych genach; baza genomowa jest opcjonalna.")
        c2.pack(fill="x", pady=(0, 12))
        self.db_entries, self.db_labels, self.db_btns = {}, {}, {}
        for key in ("blast_db", "genome_db"):
            lab = ctk.CTkLabel(c2, text=self._db_label(key), font=_font(12),
                               text_color=MUTED, anchor="w", justify="left")
            lab.pack(fill="x", padx=18, pady=(8, 0))
            self.db_labels[key] = lab
            row = ctk.CTkFrame(c2, fg_color="transparent")
            row.pack(fill="x", padx=18)
            e = ctk.CTkEntry(row, height=34, placeholder_text="ścieżka bez rozszerzenia")
            if not organisms.asset_reason(self._org(), key):
                e.insert(0, self.cfg.get(key) or self._db_proposal(key))
            e.pack(side="left", fill="x", expand=True)
            b = ghost_button(row, "Wskaż plik bazy…", lambda k=key: self._pick_db(k),
                             width=140)
            b.pack(side="left", padx=6)
            self.db_entries[key] = e
            self.db_btns[key] = b
        row = ctk.CTkFrame(c2, fg_color="transparent")
        row.pack(fill="x", padx=18, pady=(10, 14))
        primary_button(row, "Zapisz bazy", self._save_dbs, width=130).pack(side="left")
        self._blast_btns = [
            ghost_button(row, "Pobierz i zbuduj bazę RNA",
                         lambda: self._prepare_blast_only(False), width=210),
            ghost_button(row, "Pobierz i zbuduj bazę genomową",
                         lambda: self._prepare_blast_only(True), width=240)]
        self._blast_btns[0].pack(side="left", padx=6)
        self._blast_btns[1].pack(side="left")
        self._org_buttons()

        # ── what is on the disk (a report, not a setting) ──────────────────────
        st = Card(sc)
        st.pack(fill="x", pady=(0, 12))
        self.ds_card = st
        hdr = ctk.CTkFrame(st, fg_color="transparent")
        hdr.pack(fill="x", padx=18, pady=(14, 4))
        ctk.CTkLabel(hdr, text="Co jest na dysku", font=_font(15, "bold"),
                     text_color=INK).pack(side="left")
        self.ds_pill = Pill(hdr, "sprawdzam…", "info")
        self.ds_pill.pack(side="left", padx=10)
        ghost_button(hdr, "Sprawdź ponownie", lambda: self.refresh_data_status(),
                     width=150).pack(side="right")
        self.ds_time = ctk.CTkLabel(hdr, text="", font=_font(11), text_color=MUTED)
        self.ds_time.pack(side="right", padx=10)
        self.ds_box = ctk.CTkFrame(st, fg_color="transparent")
        self.ds_box.pack(fill="x", padx=12, pady=(4, 14))

    def _blocking(self):
        """The gaps that block the design."""
        out = list(env.blocking(self.checks))
        res = getattr(self, "_ds_last", None) or {}
        if self.checks and \
                not any(c.key.split(":", 1)[-1] == "local_index" for c in self.checks) and \
                any(it.get("key") == "index" and not it.get("ok") for it in res.get("items", [])):
            out.append(env.Check("local_index", "Dane", "Lokalna baza sekwencji RefSeq", False,
                                    True, "brak indeksu", env.Fix("data")))
        return out

    def _ds_reflect(self):
        """An immediate assessment of the data: the "Data and databases" list, the
        colour of the menu entry and the message on the Design page."""
        res = getattr(self, "_ds_last", None)
        if res and not res.get("error") and not getattr(self, "_ds_running", False):
            self._on_data_status((res, False))
        else:
            missing = False
            if res and not res.get("error"):
                missing = any(it["required"] and not it["ok"] for it in res.get("items", []))
            self._ds_missing = missing
        if getattr(self, "run_btn", None) is not None:
            self._gate_ok(show=False)

    def _mark_fields(self, _e=None):
        """A red frame only where something has been typed in wrongly.

        An empty data folder or missing downloaded files is **not** an error of
        this page — this is the library, and what is missing is told by the tool
        that needs it.
        """
        try:
            normal = ctk.ThemeManager.theme["CTkEntry"]["border_color"]
            if getattr(self, "data_dir", None) is not None:
                # the data folder does not have to exist: the program creates it when downloading,
                # and the path is written in here by the program itself by default
                self.data_dir.configure(border_color=normal)
        except (tk.TclError, KeyError):
            pass

    def _pick_data_dir(self):
        d = filedialog.askdirectory(title="Folder z danymi", initialdir=self.data_dir.get())
        if not d:
            return
        self.data_dir.delete(0, "end")
        self.data_dir.insert(0, d)
        self._mark_fields()
        self.cfg["local_folder"] = d
        self._db_fields_refresh()
        self._data_msg("Sprawdzam zawartość folderu…")

        def work():
            try:
                self.q.put(("data_done", (self.bridge.scan(d), d)))
            except datasets.CancelledError:
                # the user pressed "Przerwij": that is not an error, and calling it
                # one made a deliberate decision look like a fault
                self.q.put(("data_cancelled", None))
            except Exception as e:                           # noqa: BLE001
                self.q.put(("data_error", f"{type(e).__name__}: {e}"))
        threading.Thread(target=work, daemon=True).start()

    def _apply_scan(self, f, folder):
        self.cfg["local_folder"] = folder
        if f.get("index"):
            self.cfg["local_index"] = f["index"]
        for key, k2 in (("blast_db", "rna_db"), ("genome_db", "genome_db")):
            if f.get(k2):
                self.cfg[key] = f[k2]
        # the databases that were found go into the fields, and where there is nothing, a
        # proposal stays: the place the program will build them in
        self._db_fields_refresh()
        lines = [f"Indeks sekwencji : {f.get('index') or '— brak'}",
                 f"Pliki GenBank RNA: {len(f.get('gbff') or [])}",
                 f"FASTA RNA        : {f.get('rna_fna') or '— brak'}",
                 f"Baza BLAST RNA   : {f.get('rna_db') or '— brak'}",
                 f"Baza BLAST genom : {f.get('genome_db') or '— brak (opcjonalna)'}"]
        self._data_msg(None, "\n".join(lines))
        save_settings(self.cfg)
        self.refresh_checks()

    def _db_proposal(self, key):
        """The place the program will build the BLAST database of this organism in —
        the same one "Download and build the database..." will use. The field is
        filled in at once, so that it is visible where the database will be
        created before it is even created."""
        folder = self.cfg.get("local_folder") or self._default_data()
        return datasets.blast_db_path(folder, self._org(), key == "genome_db")

    def _db_label(self, key):
        why = organisms.asset_reason(self._org(), key)
        if why:
            return "Baza genomowa — niedostępna: " + why
        name = datasets.blast_db_name(self._org(), key == "genome_db")
        return ("Baza genomowa — opcjonalna (" if key == "genome_db"
                else "Baza RNA (") + name + ")"

    def _db_fields_refresh(self):
        """The labels and the paths of the databases after a change of the organism or
        of the data folder. Paths to existing databases typed in by hand are left
        untouched."""
        for key, e in getattr(self, "db_entries", {}).items():
            try:
                why = organisms.asset_reason(self._org(), key)
                self.db_labels[key].configure(text=self._db_label(key))
                cur = e.get().strip()
                if why:
                    self._set_entry(e, "")
                elif not cur or not datasets.blast_db_exists(cur):
                    self._set_entry(e, self.cfg.get(key) or self._db_proposal(key))
                e.configure(state="disabled" if why else "normal")
                self.db_btns[key].configure(state="disabled" if why else "normal")
            except (AttributeError, KeyError, tk.TclError):
                pass

    def _pick_db(self, key):
        fn = filedialog.askopenfilename(title="Wskaż dowolny plik bazy BLAST (.nsq/.nin/.nal)")
        if fn:
            base = re.sub(r"(\.\d\d)?\.(n[a-z]{2})$", "", fn)
            e = self.db_entries[key]
            e.delete(0, "end")
            e.insert(0, base)
            self._save_dbs()

    def _save_dbs(self):
        """Saves the paths of the databases. The path the program will itself build
        this organism's database in is allowed even when the database is not there
        yet — "What is on the disk" will say that it is missing anyway. Every other
        path has to point to an existing database, because a typo in it is not
        visible until the computation."""
        vals, later = {}, []
        for key, e in self.db_entries.items():
            v = re.sub(r"(\.\d\d)?\.(n[a-z]{2})$", "", e.get().strip())
            if v and self.bridge.kind == "local" and not datasets.blast_db_exists(v):
                if os.path.normpath(v) != os.path.normpath(self._db_proposal(key)):
                    messagebox.showerror(APP_NAME, f"Nie znaleziono bazy BLAST: {v}")
                    return
                later.append(v)
            vals[key] = v
        self.cfg.update(vals)
        save_settings(self.cfg)
        self.refresh_checks()
        self.refresh_data_status()
        if later:
            self._data_msg(L("Zapisano. Tych baz jeszcze nie ma — powstaną w tym miejscu "
                             "przy „Pobierz dane…” albo „Pobierz i zbuduj bazę…”.",
                             "Saved. These databases do not exist yet — they will be built "
                             "here by “Download data…” or “Download & build…”."))

    def _data_busy_start(self, what):
        if self.busy:
            messagebox.showinfo(APP_NAME, f"Trwa: {self.busy}")
            return False
        if self.bridge.kind == "local" and not shutil.which("makeblastdb"):
            messagebox.showerror(APP_NAME, "Brak BLAST+ (makeblastdb). Zainstaluj go na stronie "
                                           "„Środowisko”.")
            return False
        self.busy = what
        self.cancel_event.clear()
        gc.collect()                       # the Tk garbage is cleaned up in the window thread, not in the worker one
        self._close_progress()
        try:
            self._pdlg = ProgressDialog(self, what[:1].upper() + what[1:], self._cancel_data)
        except Exception:                                    # noqa: BLE001
            # The work matters more than the window that shows it. A fault here
            # used to stop the download before it started, leaving the program
            # "busy" for good and the user with no sign that anything had
            # happened - see 4.8.5 in CHANGELOG.md.
            import traceback
            traceback.print_exc()
            self._pdlg = None
        return True

    def _close_progress(self):
        d = getattr(self, "_pdlg", None)
        self._pdlg = None
        if d is not None:
            try:
                d.close()
            except tk.TclError:
                pass

    # ── organizm ───────────────────────────────────────────────────────────────
    PATH_KEYS = ("local_folder", "local_index", "blast_db", "genome_db")

    def _org(self):
        o = self.cfg.get("organism")
        ok = isinstance(o, dict) and (o.get("urls") or o.get("source") == "custom")
        return o if ok else organisms.HUMAN

    def _org_key(self, o=None):
        o = o or self._org()
        return o.get("slug") or "Homo_sapiens"

    def _org_label(self):
        o = self._org()
        return "organizm: " + o["name"]

    def _default_data(self):
        return datasets.org_folder(DEFAULT_DATA, self._org())

    def _render_org_info(self):
        for w in self.org_info.winfo_children():
            w.destroy()
        o = self._org()
        basis = o.get("select") or organisms.select_basis(o.get("taxid"))
        basis_txt = {"MANE Select": L("MANE Select (najwyższa pewność)",
                                      "MANE Select (highest confidence)"),
                     "RefSeq Select": L("RefSeq Select", "RefSeq Select"),
                     "Ensembl canonical": L("Ensembl canonical (u człowieka: MANE Select)",
                                            "Ensembl canonical (human: MANE Select)"),
                     "jedyny wariant": L("geny bez intronów (bakterie, archeony, wirusy): jeden "
                                         "transkrypt na gen, pary bez złącza — DNaza i kontrola "
                                         "−RT obowiązkowo",
                                         "genes without introns (bacteria, archaea, viruses): one "
                                         "transcript per gene, pairs without a junction — DNase "
                                         "and a −RT control are mandatory")}.get(
            basis, L("heurystyka: „transcript variant 1” albo najdłuższy kodujący — warto "
                     "sprawdzić lub wskazać wariant ręcznie",
                     "heuristic: “transcript variant 1” or the longest coding one — worth "
                     "checking or choosing manually"))
        pre = {t: L(pl, en) for _n, t, pl, en in organisms.PRESETS}
        common = pre.get(int(o.get("taxid") or 0)) or o.get("common") or ""
        custom = o.get("source") == "custom"
        if custom:
            basis = "custom"
            basis_txt = L("z adnotacji: MANE Select / Ensembl canonical / RefSeq Select, gdy są "
                          "oznaczone w pliku; inaczej najdłuższy kodujący — warto sprawdzić",
                          "from the annotation: MANE Select / Ensembl canonical / RefSeq Select "
                          "when tagged in the file; otherwise the longest coding one — worth "
                          "checking")
        rows = [(L("Gatunek", "Species"), f"{o['name']}" + (f" ({common})" if common else "")
                 + (f" · taxid {o.get('taxid')}" if o.get("taxid") else "")),
                (L("Genom referencyjny", "Reference genome"),
                 (f"{o.get('assembly_name', '—')} · " + self._org_source_text(o)) if custom else
                 f"{o.get('assembly', '—')} ({o.get('assembly_name', '—')}) · "
                 f"{o.get('annotation', 'NCBI RefSeq')}"),
                (L("Wersja danych", "Data version"), organisms.version_label(o)),
                (L("Wariant główny", "Main variant"), basis_txt),
                (L("Folder danych", "Data folder"), self._default_data())]
        self.org_info.grid_columnconfigure(1, weight=1)
        for r, (k, v) in enumerate(rows):
            ctk.CTkLabel(self.org_info, text=k, font=_font(12), text_color=MUTED,
                         anchor="w").grid(row=r, column=0, sticky="nw", padx=(0, 16), pady=2)
            ctk.CTkLabel(self.org_info, text=v, font=_font(12),
                         text_color=WARN if (k == L("Wariant główny", "Main variant")
                                             and basis in ("heurystyka", "custom")) else INK,
                         anchor="w", justify="left", wraplength=300).grid(
                row=r, column=1, sticky="we", pady=2)
            fitwrap(self.org_info.grid_slaves(row=r, column=1)[0])
            if k == L("Wersja danych", "Data version"):
                note, col = self._update_notice(o)
                if note:
                    lab = self.org_info.grid_slaves(row=r, column=1)[0]
                    lab.configure(text=v + "  ·  " + note, text_color=col if col == WARN
                                  else INK)

    @property
    def _cert_declined(self):
        if "_cert_declined_set" not in self.__dict__:
            self.__dict__["_cert_declined_set"] = set()
        return self.__dict__["_cert_declined_set"]

    @staticmethod
    def _ca_files():
        return [os.path.join(CONFIG_DIR, net.CA_NAME),
                os.path.join(CONFIG_DIR, net.USER_CA_NAME)]

    #: how long the certificates exported from Windows are good for
    CA_FRESH_DAYS = 7

    def _export_ca(self):
        """The trusted Windows certificates for the program, exported at most once
        a week.

        The export asks PowerShell as well (it is the only way to see the machine
        and group-policy stores), and starting PowerShell costs a second or two of
        the computer's time. Doing that at every start was paying it for a list
        that changes a few times a year, so the file is reused while it is fresh.
        """
        path = os.path.join(CONFIG_DIR, net.CA_NAME)
        try:
            try:
                age = time.time() - os.path.getmtime(path)
                fresh = os.path.getsize(path) > 0 and age < self.CA_FRESH_DAYS * 86400
            except OSError:
                fresh = False
            if (fresh or net.export_windows_roots(path)) and \
                    not net._INSTALLED["how"].startswith("truststore"):
                net.install(self._ca_files())
        except Exception:                                    # noqa: BLE001
            pass

    # ── the certificate of a program intercepting HTTPS ────────────────────────
    def _cert_flow(self, err, retry=None):
        """A certificate error: reading the certificate the connection is signed with
        and asking whether to trust it (instead of the error message alone)."""
        def work():
            chain = []
            try:
                chain = net.fetch_chain(net.TEST_HOST)
            except Exception:                                # noqa: BLE001
                pass
            self.q.put(("cert_offer", (chain, err, retry)))
        threading.Thread(target=work, daemon=True).start()

    def _on_cert_offer(self, data):
        chain, err, retry = data
        root = net.pick_root(chain)
        user_file = os.path.join(CONFIG_DIR, net.USER_CA_NAME)
        help_ = tr(net.CERT_HELP_PL) + "\n\n" + str(err)
        if root is None:
            messagebox.showerror(APP_NAME, help_ + "\n\n" + L(
                "Nie udało się odczytać certyfikatu, którym podpisane jest połączenie.",
                "Could not read the certificate that signs the connection."))
            return
        info = net.describe(root)
        trusted = {c["sha256"] for c in net.trusted_by_user(user_file)}
        if info["sha256"] in trusted or info["sha256"] in self._cert_declined:
            messagebox.showerror(APP_NAME, help_)
            return
        who = info["subject"] or info["issuer"] or "?"
        if net.is_public_ca(root):
            msg = L(
                "Python nie zna certyfikatu, którym podpisane jest połączenie z NCBI:\n\n"
                f"   {who}\n"
                f"   SHA-256: {info['sha256'][:47]}…\n\n"
                "To PUBLICZNY urząd certyfikacji z listy zaufanych przeglądarek (Mozilla) — "
                "połączenie jest oryginalne, nikt go nie przechwytuje. Windows pobiera takie "
                "certyfikaty dopiero „na żądanie”, więc Python jeszcze go nie widzi.\n\n"
                "Ufać temu certyfikatowi w GyraCore? (bezpieczne; na stałe rozwiązuje to też "
                "pakiet certifi albo truststore ze strony „Środowisko”)",
                "Python does not know the certificate that signs the connection to NCBI:\n\n"
                f"   {who}\n"
                f"   SHA-256: {info['sha256'][:47]}…\n\n"
                "This is a PUBLIC certificate authority from the browsers' trusted list "
                "(Mozilla) — the connection is genuine, nobody intercepts it. Windows downloads "
                "such certificates only “on demand”, so Python cannot see it yet.\n\n"
                "Trust this certificate in GyraCore? (safe; the certifi or truststore package "
                "on the “Environment” page also fixes this permanently)")
        else:
            msg = None
        msg = msg or L(
            "Połączenie z serwerem NCBI jest podpisane certyfikatem, którego Python nie zna:\n\n"
            f"   {who}\n"
            f"   ważny do: {info['not_after']}\n"
            f"   SHA-256: {info['sha256'][:47]}…\n\n"
            "Zwykle to antywirus ze skanowaniem HTTPS (np. Avast, AVG, ESET, Kaspersky, "
            "Bitdefender) albo sieć uczelni / firmy. Jeśli rozpoznajesz tę nazwę, GyraCore może "
            "ufać TEMU JEDNEMU certyfikatowi (tylko w tym programie; połączenia dalej są "
            "w pełni sprawdzane). Jeśli nazwy nie rozpoznajesz — wybierz „Nie” i zapytaj "
            "administratora.\n\nUfać temu certyfikatowi?",
            "The connection to the NCBI server is signed with a certificate Python does not "
            "know:\n\n"
            f"   {who}\n"
            f"   valid until: {info['not_after']}\n"
            f"   SHA-256: {info['sha256'][:47]}…\n\n"
            "This is usually an antivirus with HTTPS scanning (e.g. Avast, AVG, ESET, Kaspersky, "
            "Bitdefender) or a university / company network. If you recognise this name, "
            "GyraCore can trust THIS ONE certificate (only in this program; connections are "
            "still fully verified). If you do not recognise the name, choose “No” and ask your "
            "administrator.\n\nTrust this certificate?")
        if not messagebox.askyesno(APP_NAME, msg, icon="warning"):
            self._cert_declined.add(info["sha256"])
            return
        if not net.trust(root, user_file):
            messagebox.showerror(APP_NAME, L("Nie udało się zapisać certyfikatu w ",
                                             "Could not save the certificate in ") + user_file)
            return
        net.install(self._ca_files())
        self.refresh_checks()
        if retry is not None:
            retry()
        else:
            messagebox.showinfo(APP_NAME, L("Certyfikat dodany do zaufanych w GyraCore. "
                                            "Spróbuj ponownie.",
                                            "Certificate added to trusted ones in GyraCore. "
                                            "Please try again."))

    def _pick_blast_dir(self):
        """Pointing to a folder with BLAST+ already installed (e.g. from the NCBI
        installer)."""
        from gyracore_primer.system import blast
        d = filedialog.askdirectory(title=tr("Folder z programami BLAST+ (bin)"))
        if not d:
            return
        found = blast.find_dir({"blast_bin": d})
        if not found:
            messagebox.showwarning(APP_NAME, tr(
                "W tym folderze nie ma programów BLAST+ (blastn, makeblastdb, blastdbcmd). "
                "Wskaż folder „bin” z paczki NCBI."))
            return
        self.cfg["blast_bin"] = found
        save_settings(self.cfg)
        blast.ensure_path(self.cfg)
        self._toast(tr("Znaleziono BLAST+") + f": {found}")
        self.refresh_checks()

    def _clear_user_certs(self):
        path = os.path.join(CONFIG_DIR, net.USER_CA_NAME)
        if not messagebox.askyesno(APP_NAME, L(
                "Usunąć certyfikaty dodane do zaufanych w GyraCore?",
                "Remove the certificates added to trusted ones in GyraCore?")):
            return
        try:
            os.remove(path)
        except OSError:
            pass
        self._cert_declined.clear()
        net.install(self._ca_files())
        self.refresh_checks()

    def _choose_organism(self):
        q = self.org_combo.get().split(" — ")[0].strip()
        if not q or q.startswith("──"):              # a group header in the list
            self.org_combo.set(self._org()["name"])
            return
        cur = self._org()
        if q.lower() == cur["name"].lower() or q == str(cur.get("taxid")):
            self.org_msg.configure(text=L("Ten organizm jest już wybrany (inne wersje danych: "
                                          "„Zarządzaj organizmami…”).",
                                          "This organism is already selected (other data "
                                          "versions: “Manage organisms…”)."),
                                   text_color=MUTED)
            return
        if self.busy:
            messagebox.showinfo(APP_NAME, f"Trwa: {self.busy}")
            return
        grp = [o for o in self._my_orgs()
               if q.lower() == o["name"].lower() or q == str(o.get("taxid"))]
        if grp:                                     # z listy — bez pytania NCBI
            self._select_my_org(self._active_version(grp))
            return
        self.org_btn.configure(state="disabled")
        pre = next((t for n, t, pl, en in organisms.PRESETS
                    if q.lower() in (n.lower(), pl.lower(), en.lower())), None)
        ens = organisms.PRESET_SOURCE.get(pre) == "ensembl"
        self.org_msg.configure(text=L("Szukam genomu referencyjnego w Ensembl…",
                                      "Looking up the reference genome in Ensembl…") if ens else
                               L("Szukam genomu referencyjnego w NCBI…",
                                 "Looking up the reference genome in NCBI…"),
                               text_color=MUTED)
        def work():
            for attempt in (1, 2):
                try:
                    if ens:                          # plants from the list — Ensembl Plants
                        from gyracore_primer.data import ensembl
                        prof = ensembl.resolve(q)
                    else:
                        prof = organisms.resolve(q)
                    self.q.put(("organism", (prof, None)))
                    return
                except Exception as e:                       # noqa: BLE001
                    if attempt == 1 and net is not None and net.is_cert_error(e):
                        self._export_ca()                # the certificates from Windows, and retry
                        continue
                    msg = (f"{type(e).__name__}: {e}" if not isinstance(e, ValueError)
                           else str(e))
                    self.q.put(("organism", (None, msg)))
                    return
        threading.Thread(target=work, daemon=True).start()

    def _on_organism(self, data):
        prof, err = data
        self.org_btn.configure(state="normal")
        if err:
            self.org_msg.configure(text="", text_color=MUTED)
            if net is not None and "CERTIFICATE_VERIFY_FAILED" in err:
                self._cert_flow(err, retry=self._choose_organism)
                return
            messagebox.showerror(APP_NAME, err)
            return
        def apply():
            self._remember_org(prof)
            self._set_organism(prof)
            self.org_msg.configure(text=L("Wybrano: ", "Selected: ") + prof["name"],
                                   text_color=OK)
        self._covered(apply)
        self._render_my_orgs()

    def _set_organism(self, prof):
        """A change of the organism: the data paths of the current organism are
        remembered, and the new one gets its own (or the default folder
        <data>/organisms/<species>)."""
        store = self.cfg.setdefault("org_paths", {})
        store[self._org_key()] = {k: self.cfg.get(k, "") for k in self.PATH_KEYS}
        self.cfg["organism"] = prof
        self.cfg.setdefault("org_active", {})[organisms.species_key(prof)] = \
            prof.get("slug", "")
        new = store.get(self._org_key(prof)) or {}
        for k in self.PATH_KEYS:
            self.cfg[k] = new.get(k, "")
        if not self.cfg.get("local_folder"):
            self.cfg["local_folder"] = datasets.org_folder(DEFAULT_DATA, prof)
        save_settings(self.cfg)
        self.org_combo.configure(values=self._org_combo_values())
        self.org_combo.set(prof["name"])
        self._org_buttons()
        self.data_dir.delete(0, "end")
        self.data_dir.insert(0, self.cfg["local_folder"])
        self._mark_fields()                    # the frame of the folder field for the NEW organism
        self._db_fields_refresh()
        self.want_genome.configure(text=self._genome_text())
        self.org_pill.set(self._org_label(), "info")
        self._render_org_info()
        self._ds_last = None
        self._reset_data_problems()
        self._refresh_host_menu()
        if not self.cfg.get("local_index") and os.path.isdir(self.cfg["local_folder"]):
            self._autoscan(self.cfg["local_folder"], self._org_key(prof))
        else:
            self.refresh_data_status()
        self.refresh_checks()
        self._check_updates()

    def _reset_data_problems(self):
        """After a change of the organism the data checks (the index, the BLAST
        databases) and the state of the data still concern the PREVIOUS organism —
        the red marks in the menu disappear at once, and the new ones will appear
        after the check (usually immediately, from the remembered result)."""
        stale = ("local_index", "blast_db", "genome_db")
        self.checks = [c for c in (self.checks or []) if c.key.split(":", 1)[-1] not in stale]
        self._ds_missing = False

    def _autoscan(self, folder, key):
        """The data of the release are already in its folder (e.g. downloaded
        earlier) — read the paths of the index and the databases without asking
        and without changing the data source."""
        def work():
            try:
                f = self.bridge.scan(folder)
            except Exception:                                # noqa: BLE001
                f = {}
            self.q.put(("autoscan", (f, key)))
        threading.Thread(target=work, daemon=True).start()

    def _on_autoscan(self, data):
        f, key = data
        if key == self._org_key():
            for k, k2 in (("local_index", "index"), ("blast_db", "rna_db"),
                          ("genome_db", "genome_db")):
                if f.get(k2) and not self.cfg.get(k):
                    self.cfg[k] = f[k2]
                    if k in self.db_entries:
                        e = self.db_entries[k]
                        e.delete(0, "end")
                        e.insert(0, f[k2])
            save_settings(self.cfg)
            self.refresh_checks()
        self.refresh_data_status()

    def _genome_text(self):
        o = self._org()
        why = organisms.asset_reason(o, "genome_db")
        if why:
            return "Baza genomowa — niedostępna: " + why
        if o.get("source") == "custom":
            return L("Także baza BLAST z genomu organizmu do testu gDNA / pseudogenów "
                     "(opcjonalnie; duży genom — kilka GB)",
                     "Also a BLAST database of the organism's genome for the gDNA / pseudogene "
                     "test (optional; a large genome takes several GB)")
        return (L("Także genom ", "Also the genome ") + f"{o.get('assembly_name', '')} "
                + L("do testu gDNA / pseudogenów", "for the gDNA / pseudogene test")
                + " (" + L("największy plik, opcjonalnie", "largest file, optional") + ")")

    # ── „Moje organizmy” i wersje danych ───────────────────────────────────────
    def _my_orgs(self):
        lst = self.cfg.get("my_organisms")
        return [o for o in lst if isinstance(o, dict) and o.get("name")] \
            if isinstance(lst, list) else []

    @staticmethod
    def _my_label(o):
        return f"{o['name']} ({tr(organisms.version_label(o))})"

    def _species_groups(self):
        """{klucz gatunku: [wersje]} z listy „Moje organizmy”."""
        out = {}
        for o in self._my_orgs():
            out.setdefault(organisms.species_key(o), []).append(o)
        return out

    def _sorted_versions(self, grp):
        def key(v):
            try:
                return organisms._rel_sort(v)
            except Exception:                                # noqa: BLE001
                return (0, 0, 0, v.get("release", ""))
        return sorted(grp, key=lambda v: (v.get("source") == "custom", key(v)), reverse=True)

    def _active_version(self, grp):
        """The release of the species to use: the last chosen one, then a downloaded
        one, then the newest."""
        act = (self.cfg.get("org_active") or {}).get(organisms.species_key(grp[0]))
        for v in grp:
            if v.get("slug") == act:
                return v
        for v in self._sorted_versions(grp):
            if self._version_state(v)[0] == "complete":
                return v
        return self._sorted_versions(grp)[0]

    def _org_combo_values(self):
        pre = {t: L(pl, en) for _n, t, pl, en in organisms.PRESETS}
        own, names = [], set()
        for grp in self._species_groups().values():
            o = grp[0]
            if o["name"].lower() in names:
                continue
            names.add(o["name"].lower())
            tag = (L("własne pliki", "own files") if o.get("source") == "custom" else
                   pre.get(int(o.get("taxid") or 0)) or o.get("common") or "")
            own.append(o["name"] + (f" — {tag}" if tag else ""))
        vals = []
        for gpl, gen, lst in organisms.PRESET_GROUPS:
            items = [f"{n} — {L(pl, en)}" for n, _t, pl, en, _s in lst
                     if n.lower() not in names]
            if items:
                vals.append(f"──  {L(gpl, gen)}  ──")
                vals += items
        if own:
            own = [f"──  {L('Moje organizmy', 'My organisms')}  ──"] + sorted(own)
        return own + vals

    def _remember_org(self, prof):
        """The data release in the "My organisms" list (without duplicates). A newly
        determined release replaces an undetermined one ("newest" / "current") of
        that species, if that one has no data yet."""
        key = self._org_key(prof)
        sp = organisms.species_key(prof)
        pinned = not self._unpinned(prof)
        lst = []
        for o in self._my_orgs():
            if self._org_key(o) == key:
                continue
            if pinned and organisms.species_key(o) == sp and self._unpinned(o) and \
                    self._version_state(o)[0] == "none":
                continue
            lst.append(o)
        lst.append(prof)
        self.cfg["my_organisms"] = lst
        save_settings(self.cfg)

    @staticmethod
    def _unpinned(o):
        rel = o.get("release") or ""
        return o.get("source") not in ("custom", "ensembl") and o.get("kind") != "genome_gff" \
            and (not rel or rel == "latest" or rel.startswith("current"))

    def _version_folder(self, o):
        p = (self.cfg.get("org_paths") or {}).get(self._org_key(o)) or {}
        if self._org_key(o) == self._org_key():
            return self.cfg.get("local_folder") or datasets.org_folder(DEFAULT_DATA, o)
        return p.get("local_folder") or datasets.org_folder(DEFAULT_DATA, o)

    # ── the data components of a species: what is set and what can be set ────
    def _org_defaults(self, grp, resolve=True):
        """The paths the tools will compute with once this species has been chosen.
        They belong to its default release. resolve=False — only what has really
        been saved in the settings (the rest is found in the release folder, just
        as `_tool_paths` does)."""
        v = self._active_version(grp)
        if self._org_key(v) == self._org_key():
            return {k: self.cfg.get(k, "") for k in self.PATH_KEYS}
        p = dict((self.cfg.get("org_paths") or {}).get(self._org_key(v)) or {})
        if not resolve:
            return p
        folder = p.get("local_folder") or self._version_folder(v)
        found = datasets.scan_folder(folder) if folder and os.path.isdir(folder) else {}
        out = dict(p, local_folder=folder)
        for key, k2 in (("local_index", "index"), ("blast_db", "rna_db"),
                        ("genome_db", "genome_db")):
            out[key] = p.get(key) or found.get(k2) or ""
        return out

    def _set_org_default(self, grp, key, path):
        """Sets one data component of a species (the index or the BLAST database).
        The components are independent: the index can come from one release and
        the BLAST database from another — the window then says plainly that the
        data come from two releases."""
        v = self._active_version(grp)
        vkey = self._org_key(v)
        if vkey == self._org_key():
            self.cfg[key] = path
            self.cfg.setdefault("org_paths", {})[vkey] = \
                {k: self.cfg.get(k, "") for k in self.PATH_KEYS}
        else:
            store = self.cfg.setdefault("org_paths", {}).setdefault(vkey, {})
            store[key] = path
        save_settings(self.cfg)
        if vkey == self._org_key():
            self._db_fields_refresh()
            self.refresh_checks()
            self.refresh_data_status()

    def _org_candidates(self, grp):
        """What of this species' data lies on the disk — across all its releases.
        Returns {component key: [{path, version, size_mb}], 'other': [...]}."""
        out = {"local_index": [], "blast_db": [], "genome_db": [], "other": []}
        seen = set()
        for v in self._sorted_versions(grp):
            folder = self._version_folder(v)
            if not folder or not os.path.isdir(folder):
                continue
            try:
                f = datasets.scan_folder(folder)
            except Exception:                                # noqa: BLE001
                continue
            for key, k2 in (("local_index", "index"), ("blast_db", "rna_db"),
                            ("genome_db", "genome_db")):
                path = f.get(k2)
                if path and path not in seen:
                    seen.add(path)
                    out[key].append({"path": path, "version": v,
                                     "size_mb": datasets._size_mb(
                                         [path] if key == "local_index"
                                         else datasets._db_files(path))})
            for path in f.get("other_db") or []:
                if path not in seen:
                    seen.add(path)
                    out["other"].append({"path": path, "version": v,
                                         "size_mb": datasets._size_mb(
                                             datasets._db_files(path))})
        return out

    def _version_of_path(self, grp, path):
        """Which data release this file comes from (None — from outside the species'
        folders)."""
        if not path:
            return None
        p = os.path.normpath(path)
        best = None
        for v in grp:
            folder = self._version_folder(v)
            if not folder:
                continue
            f = os.path.normpath(folder)
            if p == f or p.startswith(f + os.sep):
                if best is None or len(f) > len(self._version_folder(best)):
                    best = v
        return best

    def _version_state(self, o):
        """('complete' | 'partial' | 'none', rozmiar w bajtach, folder)."""
        folder = self._version_folder(o)
        if not folder or not os.path.isdir(folder):
            return "none", 0, folder
        try:
            f = datasets.scan_folder(folder)
        except Exception:                                    # noqa: BLE001
            f = {}
        size = 0
        for root, _d, fs in os.walk(folder):
            for fn in fs:
                try:
                    size += os.path.getsize(os.path.join(root, fn))
                except OSError:
                    pass
        if f.get("index") and f.get("rna_db"):
            return "complete", size, folder
        return ("partial" if size else "none"), size, folder

    def _org_source_text(self, o):
        if o.get("source") == "custom":
            kind = (L("transkryptom", "transcriptome") if o.get("kind") == "transcriptome"
                    else L("genom + adnotacja", "genome + annotation"))
            files = ", ".join(os.path.basename(v) for v in (o.get("files") or {}).values())
            return f"{L('własne pliki', 'own files')} · {kind} · {files}"
        if o.get("source") == "ensembl":
            return (f"{o.get('release', '')} · {o.get('assembly', '')} "
                    f"({o.get('assembly_name', '')})").replace(" ()", "")
        return (f"NCBI RefSeq · {o.get('assembly', '')} ({o.get('assembly_name', '')})"
                .replace(" ()", ""))

    def _render_my_orgs(self):
        """A refresh of the open "My organisms" window (if there is one)."""
        dlg = getattr(self, "_org_dlg", None)
        try:
            if dlg is not None and dlg.winfo_exists():
                dlg._busy(dlg._refresh, "both", wait_app=True)
        except tk.TclError:
            pass

    def _manage_organisms(self):
        dlg = getattr(self, "_org_dlg", None)
        try:
            if dlg is not None and dlg.winfo_exists():
                dlg.lift()
                return
        except tk.TclError:
            pass
        self._org_dlg = OrganismsDialog(self)

    def _select_my_org(self, o, refresh_dialog=True):
        if self.busy:
            messagebox.showinfo(APP_NAME, f"Trwa: {self.busy}")
            return
        if self._org_key(o) == self._org_key():
            return

        def apply():
            self._set_organism(o)
            self.org_msg.configure(text=L("Wybrano: ", "Selected: ") + self._my_label(o),
                                   text_color=OK)
        self._covered(apply)
        if refresh_dialog:
            self._render_my_orgs()

    @property
    def _server_versions(self):
        if "_server_versions_d" not in self.__dict__:
            self.__dict__["_server_versions_d"] = {}
        return self.__dict__["_server_versions_d"]

    @staticmethod
    def _vkey(o):
        """The key of the list of releases on the server: Ensembl (the species name)
        or NCBI (the taxid)."""
        if o.get("source") == "ensembl":
            return ("ens", o.get("ens_name", ""))
        return ("ncbi", int(o.get("taxid") or 0))

    @property
    def _old_loaded(self):
        if "_old_loaded_s" not in self.__dict__:
            self.__dict__["_old_loaded_s"] = set()
        return self.__dict__["_old_loaded_s"]

    def _check_updates(self, o=None, force=False, old=False):
        """The data releases of the species on the server (NCBI RefSeq or Ensembl;
        once per session) — the information about a newer version. Without a
        network: nothing happens."""
        o = o or self._org()
        if o.get("source") == "custom" or (o.get("source") != "ensembl" and not o.get("taxid")):
            return
        key = self._vkey(o)
        if key in self._server_versions and not force:
            return
        self._server_versions[key] = "loading"
        old = old or key in self._old_loaded        # once shown, the older releases stay
        if old:
            self._old_loaded.add(key)
        o = dict(o)

        def work():
            try:
                if o.get("source") == "ensembl":
                    from gyracore_primer.data import ensembl
                    v = ensembl.list_versions(o)
                else:
                    v = organisms.list_versions(int(o["taxid"]), o["name"], o.get("common", ""),
                                                   include_old=old)
            except Exception:                                # noqa: BLE001
                v = None
            self.q.put(("server_versions", (key, v)))
        threading.Thread(target=work, daemon=True).start()

    def _on_server_versions(self, data):
        key, v = data
        if v is None:
            v = "error"
        self._server_versions[key] = v
        if self._vkey(self._org()) == key and self._org().get("source") != "custom":
            self._covered_ui(self._render_org_info, page="data")
        self._render_my_orgs()

    def _update_notice(self, o):
        """(the text, the colour) — whether there is a newer release on the server
        than the chosen version."""
        if o.get("source") == "custom":
            return "", MUTED
        ens = o.get("source") == "ensembl"
        srv = "Ensembl" if ens else "NCBI"
        vers = self._server_versions.get(self._vkey(o))
        if not isinstance(vers, list) or not vers:
            return "", MUTED
        vers = [v for v in vers if v.get("assembly") == o.get("assembly")]   # the same assembly
        if not vers:
            return "", MUTED
        newest = vers[0]
        if self._unpinned(o):
            return (L("przy pobieraniu: ", "when downloaded: ")
                    + tr(organisms.version_label(newest))), MUTED
        if newest.get("slug") == o.get("slug"):
            return L(f"najnowsze wydanie w {srv} ✓", f"newest release in {srv} ✓"), OK
        mine = {v.get("slug") for v in self._my_orgs()}
        if newest.get("slug") in mine:
            return (L("masz też nowsze: ", "you also have a newer one: ")
                    + organisms.version_label(newest)), WARN
        return (L(f"w {srv} jest nowsze wydanie: ", f"a newer release is available in {srv}: ")
                + organisms.version_label(newest) + L(" — pobierzesz je w „Zarządzaj "
                                                         "organizmami”", " — download it in "
                                                         "“Manage organisms”")), WARN

    def _own_data_folder(self, o):
        """The data folder of a release inside the program folder (the program deletes
        only such a one)."""
        if not o.get("slug"):
            return None                     # from before the migration: the main data folder
        return datasets.org_folder(DEFAULT_DATA, o)

    @staticmethod
    def _is_builtin(o):
        """A built-in organism (from the program's list) — it cannot be deleted, only
        its data."""
        return o.get("source") != "custom" and int(o.get("taxid") or 0) in {
            t for _n, t, _pl, _en in organisms.PRESETS}

    def _delete_my_org(self, o, parent=None, ask=True, keep_entry=False):
        """Deletes a data release from the list and its folder in the program folder
        (keep_entry: the data only — the release stays on the list, e.g. a built-in
        organism)."""
        if self.busy:
            messagebox.showinfo(APP_NAME, f"Trwa: {self.busy}", parent=parent)
            return False
        folder = self._own_data_folder(o)
        has = bool(folder and os.path.isdir(folder))
        size = self._version_state(o)[1] if has else 0
        if ask:
            msg = (L(f"Usunąć pobrane dane wersji „{self._my_label(o)}”? Wersja zostanie na "
                     "liście — można ją pobrać ponownie.",
                     f"Delete the downloaded data of “{self._my_label(o)}”? The version stays "
                     "on the list — it can be downloaded again.") if keep_entry else
                   L(f"Usunąć wersję danych „{self._my_label(o)}”?",
                     f"Remove the data version “{self._my_label(o)}”?"))
            if has:
                msg += "\n\n" + L(f"Dane ({_fmt_size(size)}) zostaną usunięte:\n{folder}",
                                  f"The data ({_fmt_size(size)}) will be deleted:\n{folder}")
            if o.get("source") == "custom":
                msg += "\n\n" + L("Twoje pliki źródłowe (genom, adnotacja, transkryptom) nie "
                                  "są usuwane.", "Your source files (genome, annotation, "
                                                 "transcriptome) are not deleted.")
            if not messagebox.askyesno(APP_NAME, msg, icon="warning", parent=parent):
                return False
        key = self._org_key(o)
        if not keep_entry:
            self.cfg["my_organisms"] = [x for x in self._my_orgs() if self._org_key(x) != key]
        (self.cfg.get("org_paths") or {}).pop(key, None)
        save_settings(self.cfg)
        self.org_combo.configure(values=self._org_combo_values())
        if has:
            def work():
                err = ""
                for _attempt in range(3):
                    try:
                        shutil.rmtree(folder)
                        err = ""
                        break
                    except FileNotFoundError:
                        err = ""
                        break
                    except OSError as e:
                        err = str(e)
                        time.sleep(0.5)
                try:                                     # an empty species folder as well
                    os.rmdir(os.path.dirname(folder))
                except OSError:
                    pass
                self.q.put(("my_org_deleted", (self._my_label(o), folder, err)))
            threading.Thread(target=work, daemon=True).start()
        return True

    def _delete_species(self, grp, parent=None):
        if self._is_builtin(grp[0]):
            return False                       # organizmu wbudowanego nie usuwamy
        name = grp[0]["name"]
        size = sum(self._version_state(v)[1] for v in grp)
        if not messagebox.askyesno(APP_NAME, L(
                f"Usunąć organizm „{name}” ze wszystkimi wersjami danych ({len(grp)}; "
                f"{_fmt_size(size)})?",
                f"Remove the organism “{name}” with all its data versions ({len(grp)}; "
                f"{_fmt_size(size)})?"), icon="warning", parent=parent):
            return False
        for v in grp:
            self._delete_my_org(v, ask=False)
        (self.cfg.get("org_active") or {}).pop(organisms.species_key(grp[0]), None)
        save_settings(self.cfg)
        return True

    def _on_my_org_deleted(self, data):
        name, folder, err = data
        if err:
            messagebox.showwarning(APP_NAME, L(
                f"Nie udało się usunąć wszystkich danych „{name}” (plik używany przez inny "
                f"program?). Usuń folder ręcznie:\n{folder}\n\n{err}",
                f"Could not delete all data of “{name}” (a file in use by another program?). "
                f"Delete the folder manually:\n{folder}\n\n{err}"))
        else:
            self.org_msg.configure(text=L("Usunięto: ", "Deleted: ") + name, text_color=MUTED)
        self._render_my_orgs()

    def _download_version(self, v):
        """Downloading (or completing) the data of the given release: choosing that
        release and downloading into its folder."""
        if self.busy:
            messagebox.showinfo(APP_NAME, f"Trwa: {self.busy}")
            return

        def apply():
            self._remember_org(v)
            self._set_organism(v)
        self._covered(apply)
        if v.get("source") == "custom":
            self._after_cover(lambda: self._prepare_custom(self._default_data(), False))
        else:
            self._after_cover(lambda: self._prepare(download=True, folder=self._default_data()))

    def _add_ncbi_organism(self, q, on_done):
        """An organism from NCBI onto the list (without choosing it) — from the "My
        organisms" window."""
        def work():
            for attempt in (1, 2):
                try:
                    prof = organisms.resolve(q)
                    self.q.put(("org_added", (prof, None, on_done)))
                    return
                except Exception as e:                       # noqa: BLE001
                    if attempt == 1 and net is not None and net.is_cert_error(e):
                        self._export_ca()
                        continue
                    self.q.put(("org_added", (None, f"{type(e).__name__}: {e}"
                                              if not isinstance(e, ValueError) else str(e),
                                              on_done)))
                    return
        threading.Thread(target=work, daemon=True).start()

    def _add_ensembl_organism(self, q, on_done):
        """An organism from Ensembl / Ensembl Genomes onto the list (the newest
        release)."""
        def work():
            for attempt in (1, 2):
                try:
                    from gyracore_primer.data import ensembl
                    prof = ensembl.resolve(q)
                    self.q.put(("org_added", (prof, None, on_done)))
                    return
                except Exception as e:                       # noqa: BLE001
                    if attempt == 1 and net is not None and net.is_cert_error(e):
                        self._export_ca()
                        continue
                    self.q.put(("org_added", (None, f"{type(e).__name__}: {e}"
                                              if not isinstance(e, ValueError) else str(e),
                                              on_done)))
                    return
        threading.Thread(target=work, daemon=True).start()

    def _on_org_added(self, data):
        prof, err, on_done = data
        if prof is not None:
            have = {self._org_key(o) for o in self._my_orgs()}
            if self._org_key(prof) not in have:
                self._remember_org(prof)
                self.org_combo.configure(values=self._org_combo_values())
        elif net is not None and "CERTIFICATE_VERIFY_FAILED" in (err or ""):
            self._cert_flow(err)
        try:
            on_done(prof, err)
        except tk.TclError:
            pass

    def _add_custom_organism(self, name="", back=None):
        if self.busy:
            messagebox.showinfo(APP_NAME, f"Trwa: {self.busy}")
            return
        dlg = CustomOrganismDialog(self, [self._org_key(o) for o in self._my_orgs()], name=name)
        self.wait_window(dlg)
        prof = dlg.result
        if not prof:
            if back is not None:                    # from "My organisms" — back to it
                self._org_dlg = OrganismsDialog(self, sel=back)
            return

        def apply():
            self._remember_org(prof)
            self._set_organism(prof)
            self.org_msg.configure(text=L("Dodano: ", "Added: ") + prof["name"], text_color=OK)
        self._covered(apply)
        self._render_my_orgs()
        self._after_cover(lambda: self._prepare_custom(self._default_data(), False, ask=True))

    def _after_cover(self, fn, tries=100):
        """Called once the cover has disappeared (e.g. a question in a dialog does not
        appear above the cover)."""
        if (getattr(self, "_pcover", None) is not None or getattr(self, "_in_covered", False)) \
                and tries > 0:
            self.after(100, lambda: self._after_cover(fn, tries - 1))
            return
        fn()

    def _org_buttons(self):
        """The data buttons depend on the organism: from NCBI — downloading, a custom
        one — building from the user's files."""
        if getattr(self, "_dl_btns", None) is None:
            return
        custom = self._org().get("source") == "custom"
        for b in self._dl_btns + [self._custom_btn]:
            b.pack_forget()
        if custom:
            self._custom_btn.pack(side="left")
        else:
            self._dl_btns[0].pack(side="left")
            self._dl_btns[1].pack(side="left", padx=6)
            self._dl_btns[2].pack(side="left")
        self._blast_btns[0].configure(text=tr("Zbuduj bazę RNA z plików organizmu" if custom
                                              else "Pobierz i zbuduj bazę RNA"))
        self._blast_btns[1].configure(text=tr("Zbuduj bazę genomową z pliku genomu" if custom
                                              else "Pobierz i zbuduj bazę genomową"))
        has_g = organisms.has_genome(self._org())
        self._blast_btns[1].configure(state="normal" if has_g else "disabled")
        if getattr(self, "want_genome", None) is not None:
            if not has_g:
                self.want_genome.deselect()
            self.want_genome.configure(state="normal" if has_g else "disabled",
                                       text=self._genome_text())

    def _prepare_custom(self, folder, want_g, ask=True):
        """The index and the BLAST databases of a custom organism from the user's
        files."""
        from gyracore_primer.data import custom as hf_custom
        o = self._org()
        miss = hf_custom.check_files(o, self._gui_path(folder) or "")
        if miss:
            messagebox.showerror(APP_NAME, L("Nie ma plików organizmu (przeniesione albo "
                                             "usunięte?):\n", "The organism's files are "
                                             "missing (moved or deleted?):\n")
                                 + "\n".join(miss) + "\n\n"
                                 + L("Usuń organizm z listy i dodaj go ponownie.",
                                     "Remove the organism from the list and add it again."))
            return
        if ask and not messagebox.askyesno(APP_NAME, L(
                f"Zbudować indeks transkryptów i bazę BLAST RNA dla „{self._my_label(o)}” "
                f"z Twoich plików?\n\nDane: {folder}\n\nDuży genom: od kilku do kilkunastu "
                "minut. Pliki źródłowe zostają tam, gdzie są.",
                f"Build the transcript index and the RNA BLAST database for "
                f"“{self._my_label(o)}” from your files?\n\nData: {folder}\n\nLarge genome: "
                "several to a dozen or so minutes. The source files stay where they are.")):
            return
        if not self._data_busy_start("przygotowanie danych"):
            return
        self.data_dir.delete(0, "end")
        self.data_dir.insert(0, folder)
        self._mark_fields()

        def work():
            try:
                f = self.bridge.prepare(folder, want_g, False, self._data_cb, self.cancel_event,
                                        org=o)
                self.q.put(("data_done", (f, folder)))
            except datasets.CancelledError:
                # the user pressed "Przerwij": that is not an error, and calling it
                # one made a deliberate decision look like a fault
                self.q.put(("data_cancelled", None))
            except Exception as e:                           # noqa: BLE001
                self.q.put(("data_error", f"{type(e).__name__}: {e}"))
        threading.Thread(target=work, daemon=True).start()

    def _prepare(self, download, folder=None):
        folder = folder or self.data_dir.get().strip() or self._default_data()
        want_g = bool(self.want_genome.get())
        if self._org().get("source") == "custom":
            self._prepare_custom(folder, want_g)
            return
        o = self._org()
        if download and self._unpinned(o) and o.get("slug") not in self._pin_tried:
            # first determine the specific annotation release — the data will land in its folder
            self._pin_tried.add(o.get("slug"))
            default = folder == self._default_data()
            self._data_msg(L("Ustalam wersję danych w NCBI…",
                             "Determining the data version in NCBI…"))

            def pin():
                try:
                    p = organisms.pin_release(o)
                except Exception:                            # noqa: BLE001
                    p = o
                self.q.put(("pinned", (o, p, default, None if default else folder)))
            threading.Thread(target=pin, daemon=True).start()
            return
        need = 6 + (4 if want_g else 0)
        free = datasets.disk_free_gb(folder) if self.bridge.kind == "local" else -1
        if download and 0 <= free < need:
            if not messagebox.askyesno(APP_NAME, f"Wolne miejsce: {free:.1f} GB, zalecane "
                                                 f"≥ {need} GB. Kontynuować?"):
                return
        o = self._org()
        if download and not messagebox.askyesno(
                APP_NAME, L(f"Pobrać dane {'Ensembl' if o.get('source') == 'ensembl' else 'RefSeq'} "
                            f"({o['name']}, {organisms.version_label(o)}) "
                            f"z serwera {'Ensembl' if o.get('source') == 'ensembl' else 'NCBI'} "
                            f"do:\n{folder}\n\nTo może potrwać od kilkunastu "
                            "minut do godziny.",
                            f"Download {'Ensembl' if o.get('source') == 'ensembl' else 'RefSeq'} data "
                            f"({o['name']}, {organisms.version_label(o)}) "
                            f"from {'Ensembl' if o.get('source') == 'ensembl' else 'NCBI'} "
                            f"to:\n{folder}\n\nThis can take from several minutes "
                            "to an hour.")):
            return
        if not self._data_busy_start("przygotowanie danych"):
            return
        if folder == self._default_data():
            self.data_dir.delete(0, "end")
            self.data_dir.insert(0, folder)
            self._mark_fields()

        def work():
            try:
                f = self.bridge.prepare(folder, want_g, download, self._data_cb,
                                        self.cancel_event, org=o)
                self.q.put(("data_done", (f, folder)))
            except datasets.CancelledError:
                # the user pressed "Przerwij": that is not an error, and calling it
                # one made a deliberate decision look like a fault
                self.q.put(("data_cancelled", None))
            except Exception as e:                           # noqa: BLE001
                self.q.put(("data_error", f"{type(e).__name__}: {e}"))
        threading.Thread(target=work, daemon=True).start()

    @property
    def _pin_tried(self):
        if "_pin_tried_s" not in self.__dict__:
            self.__dict__["_pin_tried_s"] = set()
        return self.__dict__["_pin_tried_s"]

    def _on_pinned(self, data):
        old, new, default, folder = data
        self._data_msg("")
        if new.get("slug") != old.get("slug"):
            def apply():
                self._remember_org(new)
                self._set_organism(new)
            self._covered(apply)
            self._render_my_orgs()
        self._after_cover(lambda: self._prepare(
            download=True, folder=self._default_data() if default else folder))

    def _prepare_blast_only(self, genome):
        folder = self.cfg.get("local_folder") or self._default_data()
        o = self._org()
        if o.get("source") == "custom":
            if genome and not (o.get("files") or {}).get("genome"):
                messagebox.showinfo(APP_NAME, tr("Ten organizm nie ma pliku genomu — dodano go "
                                                 "z samego transkryptomu."))
                return
            self._prepare_custom(folder, genome)
            return
        if not messagebox.askyesno(APP_NAME, "Pobrać FASTA z NCBI i zbudować bazę BLAST "
                                             + ("genomową" if genome else "RNA")
                                             + f" w:\n{folder}/blast ?\n\n"
                                             + datasets.SIZES_HINT["genomic_fna" if genome else "rna_fna"]):
            return
        if not self._data_busy_start("budowa bazy BLAST"):
            return

        def work():
            try:
                f = self.bridge.blast_only(folder, genome, self._data_cb, self.cancel_event,
                                           org=o)
                self.q.put(("data_done", (f, folder)))
            except datasets.CancelledError:
                # the user pressed "Przerwij": that is not an error, and calling it
                # one made a deliberate decision look like a fault
                self.q.put(("data_cancelled", None))
            except Exception as e:                           # noqa: BLE001
                self.q.put(("data_error", f"{type(e).__name__}: {e}"))
        threading.Thread(target=work, daemon=True).start()

    def _data_cb(self, msg, frac):
        self.q.put(("data_prog", (msg, frac)))

    def _cancel_data(self):
        self.cancel_event.set()
        if getattr(self, "_pdlg", None) is not None:
            self._pdlg.update_progress(tr("Przerywam…"), None)

    # ══════════════════════════════════════════════════════════════════════════
    #  PAGE: ENVIRONMENT
    # ══════════════════════════════════════════════════════════════════════════
    # ══════════════════════════════════════════════════════════════════════════
    #  STRONA: ANALIZATOR OLIGO
    # ══════════════════════════════════════════════════════════════════════════
    OLIGO_KINDS = {"Starter": "primer", "Sonda": "probe"}
    # an example: a pair chosen by Primer3 on a synthetic sequence (without notes)
    OLIGO_EXAMPLE = ("CGCCCCAAAGGTAAACGAAC", "ACGAACTCCTGAGCACACAC")

    def _page_oligo(self, p):
        p.grid_columnconfigure(0, weight=2, uniform="o")
        p.grid_columnconfigure(1, weight=3, uniform="o")
        p.grid_rowconfigure(1, weight=1)
        hdr = ctk.CTkFrame(p, fg_color="transparent")
        hdr.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        ctk.CTkLabel(hdr, text="Analizator oligo", font=_font(24, "bold"),
                     text_color=INK).pack(side="left")
        left = ctk.CTkScrollableFrame(p, fg_color="transparent")
        left.grid(row=1, column=0, sticky="nsew", padx=(0, 12))
        c = Card(left, "Sekwencje", "Wklej starter, sondę albo dowolny oligonukleotyd (5′→3′, "
                                    "8–60 nt). Drugie oligo jest opcjonalne — wtedy program "
                                    "liczy też dimery między nimi.")
        c.pack(fill="x", pady=(0, 12))
        self.oligo_in, self.oligo_kind = [], []
        for i, lab in enumerate(("Oligo 1", "Oligo 2 (opcjonalnie)")):
            row = ctk.CTkFrame(c, fg_color="transparent")
            row.pack(fill="x", padx=18, pady=(12 if i == 0 else 8, 4))
            ctk.CTkLabel(row, text=lab, font=_font(12, "bold"), text_color=INK).pack(side="left")
            seg = PillSeg(row, values=list(self.OLIGO_KINDS), font_size=11)
            seg.set("Starter")
            seg.pack(side="right")
            box = ctk.CTkTextbox(c, height=58, font=_font(13, mono=True), corner_radius=10,
                                 border_width=1, border_color=LINE, fg_color=CARD2, wrap="char")
            box.pack(fill="x", padx=18)
            self.oligo_in.append(box)
            self.oligo_kind.append(seg)
        row = ctk.CTkFrame(c, fg_color="transparent")
        row.pack(fill="x", padx=18, pady=(12, 16))
        ghost_button(row, "Przykład", self._oligo_example, width=100).pack(side="left", padx=8)
        ghost_button(row, "Wyczyść", self._oligo_clear, width=90).pack(side="left")
        c = Card(left, "Warunki i progi", "Tm i struktury liczone modelem termodynamicznym "
                                          "Primer3 (SantaLucia) w warunkach z karty „4. Warunki "
                                          "reakcji” na stronie projektowania; progi i reguły jak "
                                          "przy projektowaniu.")
        c.pack(fill="x", pady=(0, 12))
        self.oligo_cond = fitwrap(ctk.CTkLabel(c, text="", font=_font(12), text_color=MUTED,
                                               anchor="w", justify="left", wraplength=300))
        self.oligo_cond.pack(fill="x", padx=18, pady=(8, 4))
        ctk.CTkLabel(c, text="Profil", font=_font(11), text_color=MUTED).pack(
            anchor="w", padx=18, pady=(6, 2))
        self.oligo_profile = PillSeg(c, values=["restrykcyjny", "standard"],
                                     command=lambda _v: self._oligo_cond_text())
        self.oligo_profile.set(self.cfg.get("params", {}).get("profile", "restrykcyjny"))
        self.oligo_profile.pack(anchor="w", padx=18, pady=(0, 16))
        cons, right = self._tool_right(p, "oligo")
        self.oligo_msg = fitwrap(ctk.CTkLabel(cons, text="Wklej sekwencję i kliknij "
                                                          "„Analizuj”.", font=_font(12),
                                              text_color=MUTED, anchor="w", justify="left",
                                              wraplength=300))
        self.oligo_msg.pack(fill="x", padx=18, pady=(4, 4))
        self._tool_actions(cons, "oligo", "Analizuj", self._oligo_run)
        self.oligo_out = ctk.CTkScrollableFrame(right, fg_color="transparent")
        self.oligo_out.pack(fill="both", expand=True, padx=8, pady=(0, 10))
        for b in self.oligo_in:
            b.bind("<Control-Return>", lambda _e=None: (self._oligo_run(), "break")[1])
        self._tool_register("oligo", self._oligo_collect, self._oligo_apply,
                            self._oligo_run, self._oligo_label)
        self._oligo_cond_text()

    def _oligo_collect(self):
        """The input and the settings of the analyser — exactly what is needed to
        repeat it."""
        from gyracore_primer.assays import oligo
        seqs, kinds = [], []
        for box, seg in zip(self.oligo_in, self.oligo_kind):
            sq = oligo.clean(box.get("1.0", "end"))
            if sq:
                seqs.append(sq)
                kinds.append(self.OLIGO_KINDS.get(seg.get(), "primer"))
        return ({"seqs": seqs, "kinds": kinds},
                {"profile": self.oligo_profile.get(), "lab": self._oligo_lab()})

    def _oligo_apply(self, inp, settings):
        """Puts the saved input into the form (without computing)."""
        kinds_pl = {v: k for k, v in self.OLIGO_KINDS.items()}
        seqs = list(inp.get("seqs") or [])
        kinds = list(inp.get("kinds") or [])
        for i, box in enumerate(self.oligo_in):
            box.delete("1.0", "end")
            if i < len(seqs):
                box.insert("1.0", seqs[i])
        for i, seg in enumerate(self.oligo_kind):
            seg.set(kinds_pl.get(kinds[i] if i < len(kinds) else "primer", "Starter"))
        prof = (settings or {}).get("profile")
        if prof:
            try:
                self.oligo_profile.set(prof)
            except (AttributeError, tk.TclError):
                pass
        self._apply_lab((settings or {}).get("lab"))
        self._oligo_cond_text()

    def _oligo_label(self):
        """A short description for the file name: the beginning of the first
        sequence."""
        try:
            from gyracore_primer.assays import oligo
            return oligo.clean(self.oligo_in[0].get("1.0", "end"))[:12]
        except (AttributeError, IndexError, tk.TclError):
            return ""

    def _oligo_lab(self):
        out = {}
        for k, dv in (("lab_mg", 3.0), ("lab_primer_nm", 500.0), ("lab_dntp", 0.8),
                      ("lab_mv", 50.0)):
            try:
                out[k] = float(self.lab[k].get().replace(",", "."))
            except (AttributeError, KeyError, ValueError, tk.TclError):
                out[k] = float((self.cfg.get("lab") or {}).get(k, dv))
        return out

    def _oligo_cond_text(self):
        lab = self._oligo_lab()
        prof = self.oligo_profile.get()
        txt = L(f"Mg²⁺ {lab['lab_mg']:g} mM · K⁺/Na⁺ {lab['lab_mv']:g} mM · dNTP "
                f"{lab['lab_dntp']:g} mM · oligo {lab['lab_primer_nm']:g} nM",
                f"Mg²⁺ {lab['lab_mg']:g} mM · K⁺/Na⁺ {lab['lab_mv']:g} mM · dNTP "
                f"{lab['lab_dntp']:g} mM · oligo {lab['lab_primer_nm']:g} nM")
        txt += "\n" + (L("Struktury w warunkach reakcji; progi: spinka ≤ 40 °C, dimer ≤ 40 °C, "
                         "dimer 3′ ≤ 30 °C.",
                         "Structures in reaction conditions; thresholds: hairpin ≤ 40 °C, "
                         "dimer ≤ 40 °C, 3′ dimer ≤ 30 °C.")
                       if prof == "restrykcyjny" else
                       L("Struktury w warunkach domyślnych Primer3; progi: spinka ≤ 45 °C, "
                         "dimer ≤ 45 °C, dimer 3′ ≤ 35 °C.",
                         "Structures in Primer3 default conditions; thresholds: hairpin ≤ 45 °C, "
                         "dimer ≤ 45 °C, 3′ dimer ≤ 35 °C."))
        try:
            self.oligo_cond.configure(text=txt)
        except (AttributeError, tk.TclError):
            pass

    def _oligo_example(self):
        for box, s in zip(self.oligo_in, self.OLIGO_EXAMPLE):
            box.delete("1.0", "end")
            box.insert("1.0", s)
        for seg in self.oligo_kind:
            seg.set("Starter")

    def _oligo_clear(self):
        for box in self.oligo_in:
            box.delete("1.0", "end")

    def _oligo_run(self):
        from gyracore_primer.assays import oligo
        seqs, kinds = [], []
        for i, (box, seg) in enumerate(zip(self.oligo_in, self.oligo_kind)):
            s = oligo.clean(box.get("1.0", "end"))
            if not s and i == 1:
                continue
            err = oligo.check(s)
            if err:
                self.oligo_msg.configure(text=L(f"Oligo {i + 1}: ", f"Oligo {i + 1}: ")
                                         + tr(err), text_color=BAD)
                return
            seqs.append(s)
            kinds.append(self.OLIGO_KINDS.get(seg.get(), "primer"))
        if getattr(self, "_oligo_busy", False):
            return
        self._oligo_busy = True
        gen = self._tool_started("oligo")
        self._oligo_cond_text()
        lab, prof = self._oligo_lab(), self.oligo_profile.get()
        self.oligo_msg.configure(text=L("Liczę…", "Computing…"), text_color=MUTED)

        def work():
            try:
                res = self.bridge.oligo(seqs, kinds, lab, prof)
                if self._tool_live("oligo", gen):        # porzucone liczenie pomijamy
                    self.q.put(("oligo_done", res))
            except Exception as e:                           # noqa: BLE001
                if self._tool_live("oligo", gen):
                    self.q.put(("oligo_error", f"{type(e).__name__}: {e}"))
        threading.Thread(target=work, daemon=True).start()

    def _on_oligo_error(self, msg):
        self._oligo_busy = False
        self._tool_running("oligo", False)
        self._tool_cancel_cmp()
        if "primer3" in msg:
            msg = L("Analizator wymaga części obliczeniowej (primer3-py) — przygotuj środowisko "
                    "na stronie „Środowisko”.", "The analyzer needs the computing part "
                    "(primer3-py) — set up the environment on the “Environment” page.") \
                + "\n" + msg
        self.oligo_msg.configure(text=tr(msg), text_color=BAD)

    def _on_oligo_done(self, res):
        self._oligo_busy = False
        self._tool_running("oligo", False)
        self._tool_show("oligo", "oligo", lambda: self._oligo_render(res), res)

    def _oligo_kv(self, parent, items):
        g = ctk.CTkFrame(parent, fg_color="transparent")
        g.pack(fill="x", padx=14, pady=(4, 2))
        for i, (k, v, state) in enumerate(items):
            f = ctk.CTkFrame(g, fg_color=CARD2, corner_radius=10)
            f.grid(row=i // 4, column=i % 4, sticky="nsew", padx=3, pady=3)
            g.grid_columnconfigure(i % 4, weight=1, uniform="kv")
            ctk.CTkLabel(f, text=k, font=_font(10, "bold"), text_color=MUTED,
                         anchor="w").pack(fill="x", padx=10, pady=(6, 0))
            col = {"ok": INK, "bad": BAD, "warn": WARN}.get(state, INK)
            ctk.CTkLabel(f, text=v, font=_font(15, "bold"), text_color=col,
                         anchor="w").pack(fill="x", padx=10, pady=(0, 6))

    def _oligo_struct(self, parent, title, lines):
        if not lines:
            return
        ctk.CTkLabel(parent, text=title, font=_font(11, "bold"), text_color=MUTED,
                     anchor="w").pack(fill="x", padx=16, pady=(6, 0))
        ctk.CTkLabel(parent, text="\n".join(lines), font=_font(12, mono=True), text_color=INK,
                     anchor="w", justify="left", fg_color=CARD2, corner_radius=8).pack(
            anchor="w", padx=16, pady=(2, 2), ipadx=8, ipady=4)

    def _oligo_notes(self, parent, issues, rules):
        for txt, col in [(x, BAD) for x in issues] + [(x, WARN) for x in rules]:
            bullet_row(parent, tr(txt), col, 12, 290).pack(fill="x", padx=16, pady=(1, 0))

    def _oligo_render(self, res):
        for w in self.oligo_out.winfo_children():
            w.destroy()
        th = res["thresholds"]

        def st(v, lim):
            return "bad" if v > lim else "ok"
        n_bad = sum(len(o["issues"]) for o in res["oligos"]) + len(
            (res.get("pair") or {}).get("issues") or [])
        n_warn = sum(len(o["rules"]) for o in res["oligos"])
        if n_bad:
            msg, col = L(f"Przekroczone progi: {n_bad}", f"Thresholds exceeded: {n_bad}"), BAD
        elif n_warn:
            msg, col = L("Struktury w normie; uwagi do zasad projektowania poniżej.",
                         "Structures within limits; notes on the design rules below."), WARN
        else:
            msg, col = L("Bez uwag — struktury i zasady projektowania w normie.",
                         "No issues — structures and design rules within limits."), OK
        self.oligo_msg.configure(text=msg, text_color=col)
        kind_l = {"primer": L("starter", "primer"), "probe": L("sonda", "probe")}
        for i, o in enumerate(res["oligos"]):
            c = ctk.CTkFrame(self.oligo_out, fg_color=CARD, corner_radius=12, border_width=1,
                             border_color=BAD if o["issues"] else LINE)
            c.pack(fill="x", pady=(0, 10), padx=4)
            ctk.CTkLabel(c, text=f"Oligo {i + 1} · {kind_l[o['kind']]} · {o['len']} nt",
                         font=_font(13, "bold"), text_color=INK, anchor="w").pack(
                fill="x", padx=16, pady=(10, 0))
            ctk.CTkLabel(c, text=f"5′-{o['seq']}-3′", font=_font(12, mono=True),
                         text_color=BRAND_LIGHT, anchor="w").pack(fill="x", padx=16)
            items = [(L("TM (REAKCJA)", "TM (REACTION)"), f"{o['tm_lab']:.1f} °C", "ok"),
                     ("TM (PRIMER3)", f"{o['tm_p3']:.1f} °C", "ok"),
                     ("GC", f"{o['gc']:.0f} %", "ok"),
                     (L("G/C W 5 NT 3′", "G/C IN 3′ 5 NT"), str(o["gc_end5"]),
                      "ok"),
                     (L("SPINKA TM", "HAIRPIN TM"), f"{o['hairpin_tm']:.0f} °C",
                      st(o["hairpin_tm"], th["hairpin"])),
                     ("HOMODIMER TM", f"{o['homodimer_tm']:.0f} °C",
                      st(o["homodimer_tm"], th["dimer"]))]
            if o["kind"] != "probe":
                items += [(L("DIMER 3′ TM", "3′ DIMER TM"), f"{o['end_dimer_tm']:.0f} °C",
                           st(o["end_dimer_tm"], th["end"])),
                          (L("PAROWANIE 3′", "3′ PAIRING"), f"{o['run3']} nt",
                           st(o["run3"], th["max3"]))]
            self._oligo_kv(c, items)
            self._oligo_notes(c, o["issues"], o["rules"])
            self._oligo_struct(c, L(f"Spinka (ΔG {o['hairpin_dg']:.1f} kcal/mol)",
                                    f"Hairpin (ΔG {o['hairpin_dg']:.1f} kcal/mol)"),
                               o["hairpin_struct"])
            self._oligo_struct(c, L(f"Homodimer (ΔG {o['homodimer_dg']:.1f} kcal/mol)",
                                    f"Homodimer (ΔG {o['homodimer_dg']:.1f} kcal/mol)"),
                               o["homodimer_struct"])
            ctk.CTkFrame(c, fg_color="transparent", height=6, width=4).pack(pady=(0, 4))
        pr = res.get("pair")
        if pr:
            c = ctk.CTkFrame(self.oligo_out, fg_color=CARD, corner_radius=12, border_width=1,
                             border_color=BAD if pr["issues"] else LINE)
            c.pack(fill="x", pady=(0, 10), padx=4)
            ctk.CTkLabel(c, text=L("Oligo 1 + Oligo 2", "Oligo 1 + Oligo 2"),
                         font=_font(13, "bold"), text_color=INK, anchor="w").pack(
                fill="x", padx=16, pady=(10, 0))
            items = [("HETERODIMER TM", f"{pr['het_tm']:.0f} °C", st(pr["het_tm"], th["dimer"])),
                     (L("DIMER 3′ TM", "3′ DIMER TM") + (f" ({pr['end_dir']})"
                                                         if pr["end_dir"] else ""),
                      f"{pr['end_tm']:.0f} °C", st(pr["end_tm"], th["end"])),
                     (L("PAROWANIE 3′", "3′ PAIRING"), f"{pr['run3']} nt",
                      st(pr["run3"], th["max3"])),
                     ("ΔTM (PRIMER3)", f"{pr['dtm']:.1f} °C",
                      "ok")]
            self._oligo_kv(c, items)
            self._oligo_notes(c, pr["issues"], [])
            self._oligo_struct(c, L(f"Heterodimer (ΔG {pr['het_dg']:.1f} kcal/mol)",
                                    f"Heterodimer (ΔG {pr['het_dg']:.1f} kcal/mol)"),
                               pr["het_struct"])
            ctk.CTkFrame(c, fg_color="transparent", height=6, width=4).pack(pady=(0, 4))
        fitwrap(ctk.CTkLabel(self.oligo_out, text=L(
            "Tm (reakcja) — w warunkach mastermiksu; Tm (Primer3) — w warunkach domyślnych "
            "Primer3 (50 mM K⁺, 1,5 mM Mg²⁺, 0,6 mM dNTP, 50 nM), w których program dobiera "
            "startery o Tm 58–62 °C. „1→2” — koniec 3′ oligo 1 na oligo 2. Sonda ma "
            "zablokowany koniec 3′, więc jej dimery 3′ nie są liczone. Model: Primer3 / "
            "SantaLucia [3] [4].",
            "Tm (reaction) — in master-mix conditions; Tm (Primer3) — in Primer3 default "
            "conditions (50 mM K⁺, 1.5 mM Mg²⁺, 0.6 mM dNTP, 50 nM), in which the program selects "
            "primers with Tm 58–62 °C. “1→2” — the 3′ end of oligo 1 on oligo 2. A probe has a "
            "blocked 3′ end, so its 3′ dimers are not computed. Model: Primer3 / SantaLucia "
            "[3] [4]."), font=_font(11), text_color=MUTED, anchor="w", justify="left",
            wraplength=300)).pack(fill="x", padx=8, pady=(2, 8))

    def _page_env(self, p):
        p.grid_columnconfigure(0, weight=1)
        p.grid_rowconfigure(2, weight=1)          # the list of checks grows, the rest does not
        hdr = ctk.CTkFrame(p, fg_color="transparent")
        hdr.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        ctk.CTkLabel(hdr, text="Środowisko", font=_font(24, "bold"), text_color=INK).pack(
            side="left")
        self.env_pill = Pill(hdr, "sprawdzam…", "info")
        self.env_pill.pack(side="left", padx=12)
        primary_button(hdr, "Zainstaluj wszystkie brakujące", self.install_missing,
                       width=240).pack(side="right")
        ghost_button(hdr, "Sprawdź ponownie", lambda: self.refresh_checks(),
                     width=150).pack(side="right", padx=8)
        # "Where to compute" makes sense only when both ways are ready — the content
        # is put in by _render_engine_row after the environment has been checked
        self.engine_row = ctk.CTkFrame(p, fg_color="transparent")
        self.engine_row.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        body = ctk.CTkFrame(p, fg_color="transparent")
        body.grid(row=2, column=0, sticky="nsew")
        body.grid_columnconfigure(0, weight=3)
        body.grid_columnconfigure(1, weight=2)
        body.grid_rowconfigure(0, weight=1)
        self.env_list = ctk.CTkScrollableFrame(body, fg_color=CARD, corner_radius=14,
                                               border_width=1, border_color=LINE)
        self.env_list.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        lc = Card(body, "Dziennik instalacji")
        lc.grid(row=0, column=1, sticky="nsew")
        self.inst_log = ctk.CTkTextbox(lc, font=_font(11, mono=True), fg_color=CARD2,
                                       corner_radius=10, wrap="word")
        readonly(self.inst_log).pack(fill="both", expand=True, padx=12, pady=12)

    def _render_engine_row(self):
        """The row above the list of checks: where the program computes and what it is
        missing for that.

        The program computes only in the system it is installed in — Windows or
        Linux. There is nothing to choose, so instead of a switch there is a
        sentence about the state of the machine.
        """
        row = getattr(self, "engine_row", None)
        if row is None or not row.winfo_exists():
            return
        for w in row.winfo_children():
            w.pack_forget()
        row.update_idletasks()
        for w in row.winfo_children():
            w.destroy()
        ways = getattr(self, "_engine_ways", None)
        if not ways:
            return
        if ways.get("native"):
            txt, col = L("Obliczenia: w tym systemie.",
                         "Computing: in this system."), MUTED
        else:
            miss = ways.get("missing") or ""
            txt = L("Nie ma jeszcze czym liczyć. Brakuje: " + miss + ". Program pobierze to "
                    "sam przyciskiem powyżej — bez uprawnień administratora.",
                    "There is nothing to compute with yet. Missing: " + miss + ". The program "
                    "will download it with the button above — without administrator rights.")
            col = WARN
        fitwrap(ctk.CTkLabel(row, text=txt, font=_font(11), text_color=col, anchor="w",
                             justify="left", wraplength=560)).pack(fill="x", padx=2)

    def refresh_checks(self, first=False):
        def work():
            cfg = dict(self.cfg)
            # we check both ways of computing in a thread: importing the packages and looking
            # for BLAST+ can take a moment, and the window is to stay responsive
            try:
                ok_here, missing = env.engine_here(cfg)
                self._engine_ways = {"native": bool(ok_here), "missing": missing}
            except Exception:                                # noqa: BLE001
                self._engine_ways = {}
            try:
                res = self.bridge.checks(cfg, self.info)
            except Exception as e:                           # noqa: BLE001
                res = env.run_checks(cfg, self.info) + [env.Check(
                    "bridge", "System", "Kontrola środowiska", False, True,
                    f"{type(e).__name__}: {e}",
                    env.Fix("info", hint="Kliknij „Sprawdź ponownie”"))]
            self.q.put(("checks", (res, first)))
        threading.Thread(target=work, daemon=True).start()

    def _render_checks(self, first=False):
        self._render_engine_row()
        self.refresh_tool_gates()
        for w in self.env_list.winfo_children():
            w.destroy()
        fitwrap(ctk.CTkLabel(self.env_list, text=self.info.description, font=_font(12),
                             text_color=MUTED, wraplength=300, justify="left",
                             anchor="w")).pack(fill="x", padx=14, pady=(12, 6))
        group = None
        # the data checks (the sequence index, the BLAST databases) belong to the library
        # and not to the environment: missing downloaded data is not a fault of the program, only
        # information for the tool that happens to need them
        env_checks = [c for c in self.checks
                      if c.key.split(":", 1)[-1] not in DATA_KEYS]
        todo = [c for c in env_checks if not c.ok]
        done = [c for c in env_checks if c.ok]
        for c in todo + done:
            g = "Do uzupełnienia" if not c.ok else c.group
            if g != group:
                group = g
                ctk.CTkLabel(self.env_list, text=group.upper(), font=_font(11, "bold"),
                             text_color=MUTED, anchor="w").pack(fill="x", padx=14, pady=(12, 2))
            row = ctk.CTkFrame(self.env_list, fg_color=CARD2, corner_radius=10)
            row.pack(fill="x", padx=10, pady=3)
            sym, col = {"ok": ("✓", OK), "warn": ("!", WARN), "error": ("✕", BAD)}[c.state]
            ctk.CTkLabel(row, text=sym, font=_font(16, "bold"), text_color=col, width=28).pack(
                side="left", padx=(10, 4), pady=8)
            tx = ctk.CTkFrame(row, fg_color="transparent")
            tx.pack(side="left", fill="x", expand=True, pady=6)
            fitwrap(ctk.CTkLabel(tx, text=c.label + ("" if c.required else "  (opcjonalne)"),
                                 font=_font(13, "bold"), text_color=INK, anchor="w",
                                 justify="left", wraplength=300)).pack(fill="x")
            fitwrap(ctk.CTkLabel(tx, text=c.detail, font=_font(11), text_color=MUTED, anchor="w",
                                 justify="left", wraplength=300)).pack(fill="x")
            # Not a paragraph about what the library is, but the one thing worth
            # knowing: which of the user's analyses this package is for.
            for_what = self._needed_for(c)
            if for_what:
                fitwrap(ctk.CTkLabel(tx, text=for_what, font=_font(11), text_color=MUTED,
                                     anchor="w", justify="left",
                                     wraplength=300)).pack(fill="x", pady=(2, 0))
            # one width for every button in these rows and a fixed
            # gap: two buttons side by side must not touch or differ
            # in size (the first one packed lands at the right edge)
            W = self.ENV_BTN_W
            if c.key == "certs_user" and net is not None:
                ghost_button(row, "Usuń", self._clear_user_certs, width=W,
                             text_color=BAD).pack(side="right", padx=(BTN_GAP, 12))
            if not c.ok and c.fix:
                if c.fix.kind == "blast":
                    ghost_button(row, "Wskaż folder…", self._pick_blast_dir, width=W).pack(
                        side="right", padx=(BTN_GAP, 12))
                    primary_button(row, "Pobierz BLAST+",
                                   lambda f=c.fix: self.install([f]), width=W).pack(
                        side="right")
                elif c.fix.kind in ("pip", "apt", "wheel"):
                    ghost_button(row, "Zainstaluj", lambda f=c.fix: self.install([f]),
                                 width=W).pack(side="right", padx=(BTN_GAP, 12))
                    if not c.required:
                        # An optional package is not part of "install everything
                        # missing" unless it is ticked here - otherwise "optional"
                        # would mean nothing. Its own button above installs it on
                        # its own. Ticking changes no layout, so no cover is needed.
                        box = ctk.CTkCheckBox(
                            row, text=tr("razem z resztą"), font=_font(11),
                            fg_color=BRAND, hover_color=BRAND_H, text_color=MUTED,
                            checkbox_width=18, checkbox_height=18, width=1)
                        if self._env_bulk.get(c.key, False):
                            box.select()
                        box.configure(command=lambda k=c.key, b=box:
                                      self._env_bulk.__setitem__(k, bool(b.get())))
                        box.pack(side="right", padx=(BTN_GAP, 0))
                elif c.fix.kind == "data":
                    ghost_button(row, "Ustaw", lambda: self.show("data"), width=W).pack(
                        side="right", padx=(BTN_GAP, 12))
                else:
                    ctk.CTkLabel(row, text=tr(c.fix.hint), font=_font(11), text_color=MUTED,
                                 wraplength=260, justify="right").pack(side="right", padx=10)
        base = lambda c: c.key.split(":", 1)[-1]               # noqa: E731
        blk = self._blocking()
        env_blk = [c for c in blk if base(c) not in DATA_KEYS]
        if env_blk:
            self.env_pill.set(f"brakuje: {len(env_blk)}", "bad")
        else:
            self.env_pill.set("wszystko na miejscu", "ok")
        # only the environment lights up in red. The data are a library: what is missing is reported
        # by the tool that needs them (the "Data for this analysis" card, the design
        # lock) — so that working with a tool that does not use the data does not
        # look broken
        self._problems["env"] = bool(env_blk)
        self._problems["data"] = False
        self._set_problem("env", self._problems["env"])
        self._set_problem("data", False)
        self._mark_fields()
        self._gate_ok(show=False)
        if first:
            self.refresh_data_status()             # jednorazowo przy starcie programu
        if first and blk:
            self.show("env")

    def _gate_ok(self, show):
        """Whether primer DESIGN can be started (the other tools have requirements of
        their own — refresh_tool_gates)."""
        if True:
            blk = self._blocking() if self.checks else None
            fasta_mode = getattr(self, "gene_input", None) is not None \
                and self._gene_mode_value() in ("fasta", "dna")
            no_blast = False
            if blk is not None and fasta_mode:
                # custom sequences: the RefSeq/NCBI data are not needed; no BLAST database = no
                # off-target check (with a warning in the report)
                no_blast = any(c.key.split(":", 1)[-1] == "blast_db" for c in blk)
                blk = [c for c in blk if c.key.split(":", 1)[-1] not in DATA_KEYS]
            if blk is None:
                msg, ok = "Sprawdzam środowisko…", False
            elif blk:
                only_data = all(c.key.split(":", 1)[-1] in DATA_KEYS for c in blk)
                msg = ("Projektowanie zablokowane — brakuje: " + ", ".join(tr(c.label.split(" — ")[0])
                                                                     for c in blk)
                       + (". Zobacz stronę „Dane i bazy”." if only_data
                          else ". Zobacz stronę „Środowisko”."))
                ok = False
            elif fasta_mode:
                msg, ok = ("Gotowe do projektowania z własnych sekwencji"
                           + (" — bez bazy BLAST RNA kontrola off-target nie zostanie wykonana."
                              if no_blast else "."), True)
            else:
                msg, ok = "Środowisko sprawdzone — wszystkie narzędzia i dane są na miejscu.", True
        self.gate_label.configure(text=msg, text_color=OK if ok else (BAD if self.checks else MUTED))
        on = ok and not self.busy
        self.run_btn.configure(state="normal" if on else "disabled",
                               fg_color=BRAND if on else ("#D9D2EA", "#352B55"))
        if show and not ok:
            messagebox.showwarning(APP_NAME, msg)
            self.show("data" if self._problems.get("data")
                      and not self._problems.get("env") else "env")
        return ok

    def _needed_for(self, c):
        """„Potrzebne do: Startery, Genotypowanie SNP” — or "" when it fits nothing
        in particular (the window's own libraries, the certificates)."""
        if c.ok or not c.fix or c.fix.kind not in ("pip", "apt", "wheel", "blast"):
            return ""
        names = dict(self.NAV_ITEMS)
        tools = []
        for pkg in (c.fix.packages or []):
            for key in env.used_by(pkg):
                if key not in tools:
                    tools.append(key)
        if c.fix.kind == "blast":
            tools = [k for k in env.used_by("BLAST+") if k not in tools] + tools
        if not tools:
            return ""
        return tr("Potrzebne do") + ": " + ", ".join(tr(names[k]) for k in tools if k in names)

    def install_missing(self):
        """Everything the program needs - plus the optional packages that are ticked.

        An optional package stays out of this unless its box on the row is ticked:
        it is not needed for the program to compute, and it has a button of its own
        right there.
        """
        fixes = [c.fix for c in self.checks
                 if not c.ok and c.fix and c.fix.kind in ("pip", "apt", "wheel", "blast")
                 and (c.required or self._env_bulk.get(c.key, False))]
        if not fixes:
            missing_data = [c for c in self.checks if not c.ok and c.required]
            if missing_data:
                messagebox.showinfo(APP_NAME, "Pakiety są zainstalowane. Brakujące dane ustaw "
                                              "na stronie „Dane i bazy”.")
                self.show("data")
            else:
                messagebox.showinfo(APP_NAME, "Wszystko jest na miejscu.")
            return
        self.install(fixes)

    def install(self, fixes):
        if self.busy:
            messagebox.showinfo(APP_NAME, f"Trwa: {self.busy}")
            return
        if self.info.system != "Linux":
            fixes = [f for f in fixes if f.kind != "apt"]
        txt = []
        for kinds, label in ((("apt",), "systemowe (apt)"),
                             (("pip",), "Python (pip)")):
            pk = sorted({p for f in fixes if f.kind in kinds for p in f.packages})
            if pk:
                txt.append(f"{label}: " + " ".join(pk))
        wheels = sorted({p for f in fixes if f.kind == "wheel" for p in f.packages})
        if wheels:
            txt.append(L("%s z PyPI do folderu użytkownika — bez uprawnień administratora"
                         % " ".join(wheels),
                         "%s from PyPI into the user's folder — no administrator rights "
                         "needed" % " ".join(wheels)))
        if any(f.kind == "blast" for f in fixes):
            txt.append(L("BLAST+ z serwera NCBI (ok. 150–300 MB) do folderu użytkownika — "
                         "bez uprawnień administratora",
                         "BLAST+ from the NCBI server (about 150–300 MB) into the user's "
                         "folder — no administrator rights needed"))
        if not txt or not messagebox.askyesno(APP_NAME, "Zainstalować?\n\n" + "\n".join(txt)
                                              ):
            return
        password = None
        if self.bridge.needs_password(fixes):
            apt = sorted({p for f in fixes if f.kind == "apt" for p in f.packages})
            dlg = PasswordDialog(self, apt)
            self.wait_window(dlg)
            if dlg.result is None:
                return
            password = dlg.result
        self.busy = "instalacja"
        self.inst_log.delete("1.0", "end")

        def work():
            log = lambda s: self.q.put(("inst_log", s))      # noqa: E731
            try:
                ok = self.bridge.install(fixes, password, log, save_blast_dir)
            except Exception as e:                           # noqa: BLE001
                log(f"Błąd: {type(e).__name__}: {e}")
                ok = False
            self.q.put(("inst_done", ok))
        threading.Thread(target=work, daemon=True).start()

    # ══════════════════════════════════════════════════════════════════════════
    #  PAGE: PRIVACY
    # ══════════════════════════════════════════════════════════════════════════
    LEGAL = {"privacy": ("Polityka prywatności", "PRIVACY_POLICY.pl.md"),
             "disclaimer": ("Wyłączenie odpowiedzialności", "DISCLAIMER.pl.md"),
             "trademarks": ("Znaki towarowe", "TRADEMARKS.pl.md")}

    def _page_privacy(self, p):
        hdr = ctk.CTkFrame(p, fg_color="transparent")
        hdr.pack(fill="x", pady=(0, 10))
        ctk.CTkLabel(hdr, text="Prywatność i zastrzeżenia", font=_font(24, "bold"),
                     text_color=INK).pack(side="left")
        self.legal_tab = PillSeg(
            hdr, values=[v[0] for v in self.LEGAL.values()],
            command=lambda lab: self._render_legal(
                next(k for k, v in self.LEGAL.items() if v[0] == lab)))
        self.legal_tab.pack(side="right")
        c = Card(p)
        c.pack(fill="both", expand=True)
        self.legal_box = ctk.CTkTextbox(c, font=_font(13), fg_color=CARD, text_color=INK,
                                        wrap="word", corner_radius=10)
        self.legal_box.pack(fill="both", expand=True, padx=14, pady=14)
        tb = self.legal_box._textbox
        tb.tag_configure("h1", font=_font(20, "bold"))
        tb.tag_configure("h2", font=_font(15, "bold"), foreground=BRAND_LIGHT, spacing1=12)
        tb.tag_configure("b", font=_font(13, "bold"))
        md_list_tags(self.legal_box, _wscale(self))
        self._render_legal("privacy")

    def _open_legal(self, section):
        self.show("privacy")
        self._render_legal(section)

    def _render_legal(self, section):
        title, fname = self.LEGAL[section]
        if i18n.LANG == "en":
            fname = {"PRIVACY_POLICY.pl.md": "PRIVACY_POLICY.md",
                     "DISCLAIMER.pl.md": "DISCLAIMER.md",
                     "TRADEMARKS.pl.md": "TRADEMARKS.md"}[fname]
        self.legal_tab.set(title)
        box = self.legal_box
        box.configure(state="normal")
        box.delete("1.0", "end")
        try:
            with open(paths.doc(fname), encoding="utf-8") as fh:
                md = fh.read()
        except OSError:
            md = f"Brak pliku {fname}"
        md_insert(box, md)
        box.configure(state="disabled")

    # ══════════════════════════════════════════════════════════════════════════
    #  STRONA: O PROGRAMIE
    # ══════════════════════════════════════════════════════════════════════════
    def _page_about(self, p):
        from gyracore_primer import methods
        sc = ctk.CTkScrollableFrame(p, fg_color="transparent")
        sc.pack(fill="both", expand=True)
        c = Card(sc)
        c.pack(fill="x", pady=(0, 12))
        row = ctk.CTkFrame(c, fg_color="transparent")
        row.pack(fill="x", padx=24, pady=24)
        ctk.CTkLabel(row, text="", image=self._img("primer_design_icon_256.png", 120)).pack(
            side="left")
        tx = ctk.CTkFrame(row, fg_color="transparent")
        tx.pack(side="left", padx=20)
        ctk.CTkLabel(tx, text="GyraCore", font=_font(14, "bold"), text_color=BRAND_LIGHT).pack(
            anchor="w")
        ctk.CTkLabel(tx, text="Primer Design", font=_font(28, "bold"), text_color=INK).pack(
            anchor="w")
        ctk.CTkLabel(tx, text=f"wersja {APP_VERSION} ({RELEASE_DATE}) · projektowanie starterów RT-qPCR", font=_font(13), text_color=MUTED).pack(anchor="w")
        ctk.CTkLabel(c, text=L(
            "Dwie strategie projektowania: pan-izoformowa (łączna ekspresja genu — jedna para wykrywa wszystkie "
            "kodujące warianty) oraz wariant główny (tylko MANE Select, starter na złączu "
            "ekson–ekson). Poniżej opis kolejnych kroków i źródła, na których się opierają.",
            "Two design strategies: pan-isoform (total gene expression — one pair detects all coding "
            "variants) and main variant (MANE Select only, primer on an exon–exon junction). "
            "Below are the design steps and the sources they are based on."),
            font=_font(13), text_color=INK, justify="left", wraplength=300,
            anchor="w").pack(fill="x", padx=24, pady=(0, 16))
        fitwrap(c.winfo_children()[-1])
        row = ctk.CTkFrame(c, fg_color="transparent")
        row.pack(fill="x", padx=24, pady=(0, 10))
        ghost_button(row, L("Folder danych", "Data folder"),
                     lambda: env.open_path(HOME), width=150).pack(side="left")
        ghost_button(row, "Plik ustawień", lambda: env.open_path(CONFIG_DIR)
                     if os.path.isdir(CONFIG_DIR) else None, width=130).pack(side="left", padx=8)
        ghost_button(row, "Historia zmian", lambda: env.open_path(
            os.path.join(HERE, "CHANGELOG.md")), width=130).pack(side="left", padx=(0, 8))
        ghost_button(row, "Polityka prywatności", lambda: self._open_legal("privacy"),
                     width=160).pack(side="left", padx=(0, 8))
        ghost_button(row, "README", lambda: env.open_path(os.path.join(
            HERE, L("README.pl.md", "README.md"))), width=100).pack(side="left")
        ghost_button(row, "Licencja", lambda: env.open_path(os.path.join(HERE, "LICENSE")),
                     width=100).pack(side="left", padx=(8, 0))
        ghost_button(row, "Znaki towarowe", lambda: self._open_legal("trademarks"),
                     width=140).pack(side="left", padx=(8, 0))
        row2 = ctk.CTkFrame(c, fg_color="transparent")
        row2.pack(fill="x", padx=24, pady=(0, 10))
        primary_button(row2, L("Dokumentacja", "Documentation"),
                       self._how_it_works, width=180).pack(side="left")
        fitwrap(ctk.CTkLabel(row2, text=L(
            "Co program liczy, jak i na jakiej podstawie — narzędzie po narzędziu, krok po "
            "kroku, razem z progami, kodem i źródłami. Do czytania bez uruchamiania "
            "czegokolwiek; PDF zapisujesz przyciskiem „Drukuj” w przeglądarce.",
            "What the program computes, how and on what basis — tool by tool, step by "
            "step, with the thresholds, the code and the sources. Readable without running "
            "anything; you save the PDF with the browser's “Print” button."),
            font=_font(11), text_color=MUTED, justify="left", anchor="w",
            wraplength=300)).pack(side="left", fill="x", expand=True, padx=(12, 0))
        self.doc_msg = fitwrap(ctk.CTkLabel(c, text="", font=_font(11),
                                            text_color=MUTED, justify="left", anchor="w",
                                            wraplength=300))
        if self._handbook:
            self._handbook_note(self._handbook)
        fitwrap(ctk.CTkLabel(c, text=L(methods.STATUS[0], methods.STATUS[1]),
                             font=_font(11), text_color=WARN, justify="left",
                             anchor="w", wraplength=300)).pack(fill="x", padx=24,
                                                               pady=(0, 10))
        fitwrap(ctk.CTkLabel(c, text=L(
            "© 2026 GyraCore. Wolne oprogramowanie na licencji GNU GPL v3.0 lub późniejszej: "
            "możesz je używać, "
            "zmieniać i rozpowszechniać; zmienione wersje rozpowszechnia się z kodem źródłowym "
            "na tej samej licencji. Program jest dostarczany BEZ JAKIEJKOLWIEK GWARANCJI. "
            "Licencje bibliotek: docs/THIRD_PARTY_LICENSES.md; cytowanie: CITATION.cff. Nazwa i logo "
            "GyraCore nie są objęte licencją GPL — zmieniona wersja musi mieć inną nazwę "
            "i logo (docs/TRADEMARKS.pl.md).",
            "© 2026 GyraCore. Free software under the GNU GPL v3.0 or later: you may use, "
            "modify and distribute "
            "it; modified versions are distributed with source code under the same license. The "
            "program comes WITH ABSOLUTELY NO WARRANTY. Library licenses: "
            "docs/THIRD_PARTY_LICENSES.md; citation: CITATION.cff. The GyraCore name and logo are "
            "not covered by the GPL — a modified version must use a different name and logo "
            "(docs/TRADEMARKS.md)."),
            font=_font(11), text_color=MUTED, justify="left", wraplength=300,
            anchor="w")).pack(fill="x", padx=24, pady=(0, 20))

        # ── aktualizacje programu ────────────────────────────────────────────
        u = Card(sc, L("Aktualizacje", "Updates"), L(
            "Własne zmiany w kodzie programu wstrzymują aktualizację — wtedy nową "
            "wersję scalasz sam, narzędziami kontroli wersji.",
            "Local changes to the program's code hold the update back — merge the new "
            "version yourself with your version-control tools."))
        u.pack(fill="x", pady=(0, 12))
        urow = ctk.CTkFrame(u, fg_color="transparent")
        urow.pack(fill="x", padx=18, pady=(10, 6))
        self.upd_btn = ghost_button(urow, "Sprawdź aktualizacje", self._check_app_update,
                                    width=190)
        self.upd_btn.pack(side="left")
        self.upd_auto = ctk.CTkCheckBox(
            urow, text=tr("Sprawdzaj raz dziennie przy starcie"), fg_color=BRAND,
            hover_color=BRAND_H, text_color=INK, font=_font(12),
            command=self._save_update_pref)
        self.upd_auto.pack(side="left", padx=16)
        if self.cfg.get("check_updates", True):
            self.upd_auto.select()
        self.upd_msg = fitwrap(ctk.CTkLabel(u, text="", font=_font(12), text_color=MUTED,
                                            anchor="w", justify="left", wraplength=300))
        self.upd_msg.pack(fill="x", padx=18, pady=(0, 12))
        self._update_where()

        # how the program designs primers
        self._about_sc = sc
        self._ref_rows = {}
        m = Card(sc, L("Jak program projektuje startery", "How the program designs primers"))
        m.pack(fill="x", pady=(0, 12))
        for i, (tpl, ten, dpl, den, refs) in enumerate(methods.STEPS, start=1):
            r = ctk.CTkFrame(m, fg_color=CARD2, corner_radius=12)
            r.pack(fill="x", padx=18, pady=4)
            ctk.CTkLabel(r, text=str(i), width=30, height=30, corner_radius=15, fg_color=BRAND,
                         text_color="#FFFFFF", font=_font(13, "bold")).pack(
                side="left", anchor="n", padx=(14, 12), pady=14)
            col = ctk.CTkFrame(r, fg_color="transparent")
            col.pack(side="left", fill="x", expand=True, pady=(12, 12), padx=(0, 14))
            hd = ctk.CTkFrame(col, fg_color="transparent")
            hd.pack(fill="x")
            ctk.CTkLabel(hd, text=L(tpl, ten), font=_font(14, "bold"), text_color=INK,
                         anchor="w").pack(side="left")
            self._ref_links(hd, methods.ref_tags(refs)).pack(side="right")
            d = ctk.CTkLabel(col, text=L(dpl, den), font=_font(12), text_color=MUTED,
                             anchor="w", justify="left", wraplength=300)
            d.pack(fill="x", pady=(2, 0))
            fitwrap(d)
        ctk.CTkFrame(m, fg_color="transparent", height=10).pack()

        # the limitations — the bullet in a separate column: the wrapped text starts
        # level with the text, not under the bullet; the source numbers are clickable
        import re as _re
        g = Card(sc, L("Czego program nie sprawdza", "What the program does not check"))
        g.pack(fill="x", pady=(0, 12))
        for pl, en in methods.LIMITS:
            txt = L(pl, en)
            tags = []
            mt = _re.search(r"\s*\[([0-9b,\s–\-]+)\]\.?\s*$", txt)
            if mt:
                tags = methods.ref_tags(mt.group(0))
                txt = txt[:mt.start()].rstrip() + "."
            row = ctk.CTkFrame(g, fg_color="transparent")
            row.pack(fill="x", padx=22, pady=6)
            row.grid_columnconfigure(1, weight=1)
            # height = the height of the text: the bullet and the first line of the text on the same line
            ctk.CTkLabel(row, text="•", font=_font(12, "bold"), text_color=BRAND_LIGHT,
                         width=14, height=1, anchor="nw").grid(row=0, column=0, sticky="nw",
                                                              padx=(0, 8))
            lb = ctk.CTkLabel(row, text=txt, font=_font(12), text_color=INK, anchor="nw",
                              justify="left", wraplength=300, height=1)
            lb.grid(row=0, column=1, sticky="ew")
            fitwrap(lb)
            if tags:
                self._ref_links(row, tags, height=1).grid(row=0, column=2, sticky="ne",
                                                          padx=(10, 0))
        ctk.CTkFrame(g, fg_color="transparent", height=12).pack()

        # the sources — a read-only text field: it can be selected with the mouse and copied
        # (Ctrl+C); the number in a separate column, the wrapped text level with the text
        z = Card(sc, L("Źródła", "References"))
        z.pack(fill="x", pady=(0, 12))
        sc_ = _wscale(self)
        fam = _font(12).cget("family")
        indent = int(50 * sc_)
        host = tk.Frame(z, bg="#19142B", height=200, bd=0, highlightthickness=0)
        host.pack(fill="x", padx=16, pady=(6, 12))
        host.pack_propagate(False)
        tx = tk.Text(host, wrap="word", bd=0, highlightthickness=0, bg="#19142B", fg="#EEEAF8",
                     font=(fam, -round(12 * sc_)), padx=int(6 * sc_), pady=int(4 * sc_),
                     selectbackground="#7C4DDB", selectforeground="#FFFFFF",
                     inactiveselectbackground="#5B32C0", tabs=(indent,),
                     spacing1=int(5 * sc_), spacing3=int(5 * sc_))
        tx.pack(fill="both", expand=True)
        tx.tag_configure("ref", lmargin1=0, lmargin2=indent)
        tx.tag_configure("num", foreground="#B08CFF", font=(fam, -round(12 * sc_), "bold"))
        tx.tag_configure("hl", background="#3D2378")
        tx.tag_raise("sel")
        for tag, ref in methods.REFERENCES:
            start = tx.index("end-1c")
            tx.insert("end", tag, ("ref", "num"), "\t" + ref + "\n", ("ref",))
            tx.tag_add("r" + tag, start, tx.index("end-1c"))
        tx.delete("end-2c", "end-1c")                # without an empty line at the end
        readonly(tx)
        tx.configure(cursor="xterm")                 # the text can be selected
        tx.bind("<Control-a>", lambda _e: (tx.tag_add("sel", "1.0", "end-1c"), "break")[1])
        tx.bind("<Control-A>", lambda _e: (tx.tag_add("sel", "1.0", "end-1c"), "break")[1])

        def fit(_e=None, n=0):
            """The height of the field = the height of the whole text (without internal
            scrolling): as long as part of the text is invisible, the field grows
            by the missing part."""
            try:
                tx.yview_moveto(0)
                top, bot = tx.yview()
                cur = max(1, host.winfo_height())
                if bot < 0.999 and n < 6:
                    host.configure(height=int(cur / max(0.2, bot - top)) + 6)
                    tx.after_idle(lambda: fit(n=n + 1))
                elif bot >= 0.999 and n == 0:
                    # za wysokie (np. po poszerzeniu okna) — zmniejsz do tekstu
                    k = tx.count("1.0", "end", "ypixels")
                    k = k[0] if isinstance(k, tuple) else k
                    h = int(k or 0) + int(16 * sc_)
                    if h > 20 and cur - h > 12:
                        host.configure(height=h)
                        tx.after_idle(lambda: fit(n=1))
            except tk.TclError:
                pass
        tx.bind("<Configure>", lambda _e: tx.after_idle(fit))
        self._refs_text = tx

    def _ref_links(self, parent, tags, height=28):
        """The source numbers as clickable links — they scroll to the source in the
        list."""
        box = ctk.CTkFrame(parent, fg_color="transparent")
        for t in tags:
            lk = ctk.CTkLabel(box, text=t, font=_font(12, "bold"), text_color=BRAND_LIGHT,
                              cursor="hand2", height=height)
            lk.pack(side="left", padx=(4, 0))
            lk.bind("<Button-1>", lambda _e=None, tag=t: self._goto_ref(tag))
            lk.bind("<Enter>", lambda _e=None, w=lk: w.configure(text_color="#FFFFFF"))
            lk.bind("<Leave>", lambda _e=None, w=lk: w.configure(text_color=BRAND_LIGHT))
        return box

    def _goto_ref(self, tag):
        """A jump (without animation, under the cover) to the source in the list; its
        row stays highlighted until another number is clicked or the page is
        changed."""
        tx = getattr(self, "_refs_text", None)
        sc = getattr(self, "_about_sc", None)
        if tx is None or sc is None:
            return
        rng = tx.tag_ranges("r" + tag)
        if not rng:
            return

        def jump():
            self._clear_ref_highlight()
            try:
                tx.tag_add("hl", rng[0], rng[1])
                self._ref_hl = True
                cv = sc._parent_canvas
                tx.update_idletasks()
                info = tx.dlineinfo(rng[0])
                y_in = info[1] if info else 0
                total = float((cv.bbox("all") or (0, 0, 0, 1))[3]) or 1.0
                view = cv.winfo_height()
                target = tx.winfo_rooty() - cv.winfo_rooty() + cv.canvasy(0) + y_in - view * 0.3
                target = max(0.0, min(target, max(0.0, total - view)))
                if getattr(sc, "_sm_job", None):          # stop the smooth scrolling
                    sc.after_cancel(sc._sm_job)
                    sc._sm_job = None
                cv.yview_moveto(target / total)
            except tk.TclError:
                pass
        self._covered(jump)

    def _clear_ref_highlight(self):
        if not getattr(self, "_ref_hl", None):
            return
        self._ref_hl = None
        try:
            self._refs_text.tag_remove("hl", "1.0", "end")
        except (AttributeError, tk.TclError):
            pass

    # ══════════════════════════════════════════════════════════════════════════
    #  THE EVENT QUEUE
    # ══════════════════════════════════════════════════════════════════════════
    def _poll(self):
        _drain_tk_garbage()
        try:
            while True:
                kind, data = self.q.get_nowait()
                getattr(self, f"_on_{kind}")(data)
        except queue.Empty:
            pass
        self.after(80, self._poll)

    def _on_log(self, line):
        self.log.insert("end", line + "\n")
        self.log.see("end")

    def _on_gene_done(self, data):
        sym, i, n = data
        self.prog.set(i / n)
        self.prog_label.configure(text=f"{i}/{n} · zakończono {sym}")

    def _show_progress(self, on):
        """The design progress bar: it appears at the start and disappears when the
        work is finished."""
        # the place for the bar is reserved — only the colour changes, not the layout
        try:
            if on:
                self.prog.configure(fg_color=CARD2, progress_color=BRAND)
            else:
                self.prog.configure(fg_color=CARD, progress_color=CARD)
        except tk.TclError:
            pass

    def _on_design_done(self, outdir):
        self.busy = None
        self.stop_btn.configure(state="disabled")
        self._gate_ok(show=False)
        self.prog.set(1)
        self._show_progress(False)
        ctx = getattr(self, "_run_ctx", None)
        if ctx:
            try:
                projects.save_after_run(ctx["dir"], ctx["name"], ctx["settings"],
                                        ctx["queries"], APP_VERSION, ctx.get("modes"),
                                        data=ctx.get("data"))
            except OSError as e:
                self._on_log(f"Nie zapisano project.json: {e}")
        self.prog_label.configure(text=f"Gotowe · projekt „{ctx['name'] if ctx else ''}” · "
                                       f"{outdir}")
        self.recompute.deselect()
        self.refresh_projects()
        pr = next((x for x in self.projects if ctx and
                   os.path.normpath(x["dir"]) == os.path.normpath(ctx["dir"])), None)
        self._open_project(pr) if pr else self.load_results(outdir)

    def _on_design_error(self, msg):
        self.busy = None
        self.stop_btn.configure(state="disabled")
        self._gate_ok(show=False)
        self._show_progress(False)
        self.prog_label.configure(text="Błąd — zobacz przebieg")
        if net is not None and "CERTIFICATE_VERIFY_FAILED" in str(msg):
            self._cert_flow(msg)
            return
        messagebox.showerror(APP_NAME, msg)

    def _on_checks(self, data):
        self.checks, first = data
        self._covered_ui(lambda: self._render_checks(first), page="env")

    def _on_data_prog(self, data):
        msg, frac = data
        if getattr(self, "_pdlg", None) is not None:
            self._pdlg.update_progress(msg, frac)

    def _data_msg(self, text, found=None):
        """The message under the data folder selection (shown only when there is
        one)."""
        try:
            if text is not None:
                self.data_status.configure(text=text)
                if text and not self.data_status.winfo_manager():
                    self.data_status.pack(fill="x", pady=(0, 4), before=self._lo_btns)
            if found is not None:
                self.data_found.configure(text=found)
                if found and not self.data_found.winfo_manager():
                    self.data_found.pack(fill="x", pady=(0, 8), before=self._lo_btns)
        except tk.TclError:
            pass

    def _data_end(self):
        self._close_progress()
        self.busy = None

    def _on_data_done(self, data):
        f, folder = data
        was_job = self.busy is not None
        self._data_end()
        if not was_job:
            self._data_msg("Sprawdzono folder.")
        self._apply_scan(f, folder)
        self._refresh_host_menu()
        self.refresh_data_status(notify=was_job)

    # ── stan danych ──────────────────────────────────────────────────────────
    DS_CACHE = os.path.join(CONFIG_DIR, "data_status_cache.json")

    @staticmethod
    def _gui_path(p):
        """The path as the window sees it; None when the window does not see it."""
        if not p:
            return ""
        m = re.match(r"^/mnt/([a-zA-Z])/(.*)$", p)
        if IS_WIN and m:
            return f"{m.group(1).upper()}:\\" + m.group(2).replace("/", "\\")
        if IS_WIN and p.startswith("/"):
            return None
        return p

    def _ds_key(self, cfg, folder):
        """A fingerprint of what "Data state" checks: the organism, the paths and the
        files (the size, the modification date). The same fingerprint = the same
        result — without checking again."""
        import glob as _glob
        sig = [cfg.get("organism", {}).get("slug", ""), cfg.get("organism", {}).get("name", ""),
               cfg.get("local_index", ""), cfg.get("blast_db", ""), cfg.get("genome_db", ""),
               folder]

        def st(p):
            try:
                x = os.stat(p)
                return [os.path.basename(p), x.st_size, int(x.st_mtime)]
            except OSError:
                return [os.path.basename(p), None]
        paths = [self._gui_path(cfg.get("local_index", ""))]
        for db in (cfg.get("blast_db", ""), cfg.get("genome_db", "")):
            g = self._gui_path(db)
            if g is None:
                return None
            if g:
                paths += sorted(_glob.glob(_glob.escape(g) + ".*"))[:200]
        f = self._gui_path(folder)
        if None in paths or f is None:
            return None
        sig += [st(p) for p in paths if p]
        for sub in ("", datasets.SOURCES_DIR if hasattr(datasets, "SOURCES_DIR") else "sources"):
            d = os.path.join(f, sub) if sub else f
            try:
                sig += [st(os.path.join(d, n)) for n in sorted(os.listdir(d))]
            except OSError:
                sig.append([d, None])
        return json.dumps(sig, default=str)

    def _ds_cache(self):
        try:
            with open(self.DS_CACHE, encoding="utf-8") as fh:
                c = json.load(fh)
            return c if isinstance(c, dict) else {}
        except (OSError, ValueError):
            return {}

    def _ds_cache_put(self, key, res):
        if not key:
            return
        c = self._ds_cache()
        c.pop(key, None)
        c[key] = res
        while len(c) > 20:
            c.pop(next(iter(c)))
        try:
            with open(self.DS_CACHE, "w", encoding="utf-8") as fh:
                json.dump(c, fh)
        except OSError:
            pass

    def _ds_cover(self, on):
        """The "Data state" card under the "Checking the data state..." cover, until
        the program has checked what is missing."""
        cv = getattr(self, "_ds_cov", None)
        if on:
            if cv is not None or not hasattr(self, "ds_card"):
                return
            if not self.ds_box.winfo_children():      # the first check: the place for the result
                ctk.CTkFrame(self.ds_box, fg_color="transparent", height=150).pack(fill="x")
            cv = ctk.CTkFrame(self.ds_card, fg_color=CARD, corner_radius=14, border_width=1,
                              border_color=LINE)
            box = ctk.CTkFrame(cv, fg_color="transparent")
            box.place(relx=0.5, rely=0.5, anchor="center")
            c = tk.Canvas(box, width=34, height=34, bg=CARD[1] if isinstance(CARD, (tuple, list))
                          else CARD, highlightthickness=0, bd=0)
            c.pack()
            c.create_oval(4, 4, 30, 30, outline="#30274F", width=3)
            arc = c.create_arc(4, 4, 30, 30, start=90, extent=100, style="arc",
                               outline="#9B7BFF", width=3)
            ctk.CTkLabel(box, text="Sprawdzam stan danych…", font=_font(12),
                         text_color=MUTED).pack(pady=(8, 0))
            cv.place(relx=0, rely=0, relwidth=1, relheight=1)
            cv.lift()
            self._ds_cov = cv
            ang = [90]

            def spin():
                if getattr(self, "_ds_cov", None) is not cv:
                    return
                ang[0] = (ang[0] - 12) % 360
                try:
                    c.itemconfigure(arc, start=ang[0])
                    self.after(40, spin)
                except tk.TclError:
                    pass
            spin()
        elif cv is not None:
            self._ds_cov = None

            def drop():
                try:
                    cv.destroy()
                except tk.TclError:
                    pass
            self.update_idletasks()               # the result drawn under the cover — then it is removed
            self.after(30, drop)

    def refresh_data_status(self, notify=False):
        if not hasattr(self, "ds_box"):
            return
        if getattr(self, "_ds_running", False):
            # a check for older settings is running — another one right after it
            self._ds_pending = bool(getattr(self, "_ds_pending", False) or notify)
            return
        folder = self.cfg.get("local_folder") or self._default_data()
        cfg = dict(self.cfg, organism=self._org())
        try:
            key = self._ds_key(cfg, folder)
        except Exception:                                    # noqa: BLE001
            key = None
        if key and not notify:
            hit = self._ds_cache().get(key)
            if hit:                                   # nothing has changed — the result at once
                f = self._gui_path(folder)
                if f:
                    hit["free_gb"] = round(datasets.disk_free_gb(f), 1)
                self._on_data_status((hit, False, key))
                return
        self._ds_running = True
        self._ds_pending = False
        self._ds_cover(True)
        self.ds_pill.set("sprawdzam…", "info")

        def work():
            try:
                res = self.bridge.data_status(cfg, folder)
                self.q.put(("data_status", (res, notify, key)))
            except Exception as e:                           # noqa: BLE001
                self.q.put(("data_status", ({"error": f"{type(e).__name__}: {e}"}, notify,
                                            None)))
        threading.Thread(target=work, daemon=True).start()

    def _on_data_status(self, data):
        res, notify, key = (data + (None,))[:3]
        self._ds_running = False
        self._mark_fields()                    # e.g. a folder just created while downloading
        if getattr(self, "_ds_pending", False) is not False or (
                key and key != self._ds_key(dict(self.cfg, organism=self._org()),
                                            self.cfg.get("local_folder") or self._default_data())):
            # the organism / the paths have changed meanwhile — check again (the cover stays)
            pend = bool(getattr(self, "_ds_pending", False)) or notify
            self._ds_pending = False
            self.refresh_data_status(notify=pend)
            return
        self._ds_last = res
        if res.get("error"):
            self._ds_sig = None
            for w in self.ds_box.winfo_children():
                w.destroy()
            self.ds_pill.set("nie można sprawdzić", "bad")
            fitwrap(ctk.CTkLabel(self.ds_box, text=res["error"], font=_font(12), text_color=BAD,
                                 anchor="w", justify="left", wraplength=300)).pack(fill="x", padx=6)
            # a failed check is a problem too: the "Data and databases" entry in the menu and the status
            # dot have to light up, otherwise the red frame is visible only on
            # tej jednej stronie
            self._ds_cover(False)
            return
        self._ds_cache_put(key, res)
        rows = list(res["items"])
        missing = [it for it in rows if it["required"] and not it["ok"]]
        self.ds_pill.set("komplet" if not missing else f"brakuje: {len(missing)}",
                         "ok" if not missing else "bad")
        self._ds_missing = bool(missing)
        # without a red dot in the menu: the library shows its state in its own place,
        # and whether an analysis will start is told by the tool that needs those data
        self.ds_time.configure(text=f"sprawdzono {res.get('checked', '')}")
        files = res.get("files") or []
        partial = [f for f in files if f["partial"]]
        # the list is rebuilt only when something in it has changed — and on
        # a visible page under the "Loading..." cover, without drawing in front of the user
        sig = json.dumps([rows, files, round(res.get("free_gb", -1), 1)], sort_keys=True,
                         default=str)
        # "the box has nothing in it" is not a nicety: after the window is rebuilt the
        # box is new and empty while the signature on the window is the old one - the
        # same trap that left the project list empty after a language switch
        if sig != getattr(self, "_ds_sig", None) or not self.ds_box.winfo_children() or \
                getattr(self, "_ds_cov", None) is not None:
            self._ds_sig = sig
            if getattr(self, "_ds_cov", None) is not None:      # the card is covered anyway
                self._render_ds(res, rows, files, partial)
            else:
                self._covered_ui(lambda: self._render_ds(res, rows, files, partial))
        self._ds_cover(False)
        if notify:
            lines = [("✓ " if it["ok"] else ("✕ " if it["required"] else "! "))
                     + f"{it['label']}: {it['detail']}" for it in rows]
            if partial:
                lines.append("! Niedokończone pobieranie: "
                             + ", ".join(f["name"] for f in partial))
            (messagebox.showinfo if not missing else messagebox.showwarning)(
                APP_NAME, ("Dane są gotowe.\n\n" if not missing else
                           "Operacja zakończona, ale czegoś brakuje.\n\n") + "\n".join(lines))

    #: what each entry of "What is on the disk" is missing, and what fetches it
    DS_FIX = {"index": ("Pobierz dane organizmu", False),
              "rna_db": ("Pobierz i zbuduj bazę RNA", True),
              "genome_db": ("Pobierz i zbuduj bazę genomową", True)}
    DS_BTN_W = 230

    def _ds_action(self, it):
        """The button for an entry that is missing: its label and what it does.

        The page used to only report what was not there. Everything it reports
        can be fetched from here — and a BLAST database cannot be built at all
        without working BLAST+, so that one leads to "Environment" instead.
        """
        label, needs_blast = self.DS_FIX.get(it["key"], ("", False))
        if not label:
            return "", None, ""
        if needs_blast:
            from gyracore_primer.system import blast
            ok, why = blast.works(self.cfg)
            if not ok:
                return (tr("Napraw w „Środowisku”"), lambda: self.show("env"),
                        why or tr("brakuje BLAST+ — bez niego bazy nie da się zbudować"))
            return label, (lambda g=(it["key"] == "genome_db"):
                           self._prepare_blast_only(g)), ""
        if "egzonów" in it.get("detail", ""):
            label = "Dodaj egzony (GFF)"
        return label, lambda: self._prepare(
            download=True, folder=self.cfg.get("local_folder") or self._default_data()), ""

    def _render_ds(self, res, rows, files, partial):
        for w in self.ds_box.winfo_children():
            w.destroy()
        for it in rows:
            r = ctk.CTkFrame(self.ds_box, fg_color=CARD2, corner_radius=10)
            r.pack(fill="x", pady=3)
            label, action, blocked = ("", None, "") if it["ok"] else self._ds_action(it)
            # red also for something optional that cannot be fetched at all: a gap the
            # user can fill and one they cannot are not the same thing
            state = "ok" if it["ok"] else ("error" if (it["required"] or blocked) else "warn")
            sym, col = {"ok": ("✓", OK), "warn": ("!", WARN), "error": ("✕", BAD)}[state]
            ctk.CTkLabel(r, text=sym, font=_font(16, "bold"), text_color=col, width=28).pack(
                side="left", padx=(10, 4), pady=8)
            tx = ctk.CTkFrame(r, fg_color="transparent")
            tx.pack(side="left", fill="x", expand=True, pady=6)
            ctk.CTkLabel(tx, text=it["label"] + ("" if it["required"] else "  (opcjonalna)"),
                         font=_font(13, "bold"), text_color=INK, anchor="w").pack(fill="x")
            ctk.CTkLabel(tx, text=it["detail"], font=_font(12), text_color=MUTED,
                         anchor="w").pack(fill="x")
            if blocked:
                fitwrap(ctk.CTkLabel(tx, text=blocked, font=_font(11), text_color=BAD,
                                     anchor="w", justify="left",
                                     wraplength=300)).pack(fill="x")
            if it.get("path"):
                ctk.CTkLabel(tx, text=it["path"], font=_font(10, mono=True), text_color=MUTED,
                             anchor="w").pack(fill="x")
            if action is not None:
                mk = ghost_button if blocked else primary_button
                mk(r, label, action, width=self.DS_BTN_W).pack(side="right", padx=10)
            if it.get("size_mb"):
                sz = it["size_mb"]
                ctk.CTkLabel(r, text=f"{sz / 1000:.2f} GB" if sz >= 1000 else f"{sz:.0f} MB",
                             font=_font(12, "bold"), text_color=INK).pack(side="right", padx=14)
        files = res.get("files") or []
        partial = [f for f in files if f["partial"]]
        if files:
            txt = "Pliki źródłowe w folderze danych: " + ", ".join(
                f"{f['name']} ({f['size_mb']:.0f} MB{', NIEDOKOŃCZONY' if f['partial'] else ''})"
                for f in files[:8])
            fitwrap(ctk.CTkLabel(self.ds_box, text=txt, font=_font(11),
                                 text_color=WARN if partial else MUTED, anchor="w",
                                 justify="left", wraplength=300)).pack(fill="x", padx=6, pady=(6, 0))
        if res.get("free_gb", -1) >= 0:
            ctk.CTkLabel(self.ds_box, text=f"Wolne miejsce na dysku z danymi: {res['free_gb']:.1f} GB",
                         font=_font(11), text_color=MUTED, anchor="w").pack(fill="x", padx=6)

    def _on_data_cancelled(self, _data=None):
        """"Przerwij" pressed: say what happens next, and do not call it an error.

        The downloads resume - the part already fetched stays in a .part file and
        the next attempt continues it with a Range request (data/datasets.py
        download()). So this says that, instead of showing an error window over a
        decision the user made on purpose.
        """
        self._data_end()
        self._data_msg(L("Pobieranie przerwane. To, co już się pobrało, zostaje — "
                         "następnym razem program ruszy od tego miejsca.",
                         "The download was stopped. What has been downloaded stays — "
                         "next time the program picks up from there."))
        self._toast(tr("Przerwano — pobrane części zostają"))
        self.refresh_data_status()

    def _on_data_error(self, msg):
        self._data_end()
        self._data_msg("Błąd: " + str(msg)[:200])
        if net is not None and "CERTIFICATE_VERIFY_FAILED" in str(msg):
            self._cert_flow(msg)
            return
        messagebox.showerror(APP_NAME, msg)

    def _on_inst_log(self, line):
        self.inst_log.insert("end", line + "\n")
        self.inst_log.see("end")

    def _on_inst_done(self, ok):
        self.busy = None
        if ok:
            messagebox.showinfo(APP_NAME, "Instalacja zakończona. Jeśli doinstalowano "
                                "pakiety Pythona, uruchom program ponownie.")
        else:
            messagebox.showerror(APP_NAME, "Instalacja nie powiodła się — zobacz dziennik.")
        importlib_invalidate()
        self._reload_platform()
        self.refresh_checks()

    def _reload_platform(self):
        """After the installation: check again what the program can compute with.
        Installing BLAST+ (and the Python packages) afterwards unlocks the tools
        that required them."""
        try:
            from gyracore_primer.system import blast
            self.cfg["blast_bin"] = blast.ensure_path(self.cfg) or self.cfg.get("blast_bin", "")
        except Exception:                                    # noqa: BLE001
            pass
        before = self.info.engine
        try:
            self.info = env.platform_info(cfg=self.cfg)
            self.bridge = bridge.make(self.info)
        except Exception:                                    # noqa: BLE001
            return
        if self.info.engine != before:
            save_settings(self.cfg)
            messagebox.showinfo(APP_NAME, L(
                "Część obliczeniowa jest już gotowa w tym systemie — program działa w pełnym "
                "trybie. Jeśli coś nie działa, uruchom go ponownie.",
                "The computing part is now ready in this system — the program runs in full "
                "mode. If something does not work, restart it."))

    def _close(self, force=False):
        if not force and self.busy and \
                not messagebox.askyesno(APP_NAME, f"Trwa: {self.busy}. Zamknąć?"):
            return
        self.cancel_event.set()
        try:
            self.cfg["genes"] = self.genes.get("1.0", "end").strip()
            save_settings(self.cfg)
        except Exception:                                    # noqa: BLE001
            pass
        self.destroy()


def importlib_invalidate():
    import importlib
    importlib.invalidate_caches()
    import site
    try:
        user_site = site.getusersitepackages()
        if user_site not in sys.path and os.path.isdir(user_site):
            sys.path.append(user_site)
    except Exception:                                        # noqa: BLE001
        pass


def run():
    ctk.set_default_color_theme("blue")
    try:
        app = GyraCorePrimerApp()
    except ConsentDeclined:
        return 1                    # the terms have not been accepted — the program does not start
    app.mainloop()
    return 0
