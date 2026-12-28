# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""How much the program may draw: what the screen and the computer can take.

Not a question about windows, which is why it does not live with them: the
answer depends on the machine and on measurements of it. Three things make the
program draw sparingly, any one of them enough - the display is at the other
end of a network, the computer runs on its battery, or its own frames were
measured slower than the eye needs.
"""
import os
import sys
import time

def _remote_session() -> bool:
    """Is this window being shown over a remote desktop?

    Then everything drawn travels over the network, and the power of the machine
    at the other end does not help at all: a smooth animation asks for a new
    frame as often as the event loop allows, and each frame is a screen update
    to send. That is why the program ran well on a laptop and badly on a server
    many times faster. Where the display is remote, the program draws less -
    the wheel moves the content in one step and the spinners turn slower.

    GYRACORE_REMOTE=1 / =0 forces it either way, which is how the two can be
    compared on one machine.
    """
    forced = os.environ.get("GYRACORE_REMOTE")
    if forced is not None:
        return forced not in ("", "0", "no", "false")
    if sys.platform.startswith("win"):        # IS_WIN is defined further down
        try:
            import ctypes
            return bool(ctypes.windll.user32.GetSystemMetrics(0x1000))  # SM_REMOTESESSION
        except Exception:                                    # noqa: BLE001
            return False
    if os.environ.get("SSH_CONNECTION") or os.environ.get("SSH_CLIENT"):
        return True
    display = os.environ.get("DISPLAY", "")
    # ":0" is this machine's own screen; "host:0" is someone else's
    return bool(display) and not display.startswith((":", "localhost:", "unix:"))


#: the display is at the other end of a network - see _remote_session()
REMOTE = _remote_session()

#: how the last scrolls actually went: a frame longer than SLOW_FRAME_MS means the
#: computer is not keeping up with the animation, below FAST_FRAME_MS it is again
SLOW_FRAME_MS, FAST_FRAME_MS = 22.0, 12.0
_SLOW = [False]
_POWER = [0.0, False]            # when the power was last checked, and the answer


def on_battery(max_age: float = 20.0) -> bool:
    """Is the computer running on its battery?

    A laptop on battery slows its processor down, sometimes a great deal, and no
    program can argue with that. What a program can do is ask for less drawing -
    the same thing that helps over a remote desktop. The answer is kept for a
    few seconds, because this is asked on every wheel click.
    """
    now = time.time()
    if now - _POWER[0] < max_age:
        return _POWER[1]
    _POWER[0], _POWER[1] = now, False
    try:
        if sys.platform.startswith("win"):
            import ctypes

            class _Power(ctypes.Structure):
                _fields_ = [("ACLineStatus", ctypes.c_ubyte),
                            ("BatteryFlag", ctypes.c_ubyte),
                            ("BatteryLifePercent", ctypes.c_ubyte),
                            ("SystemStatusFlag", ctypes.c_ubyte),
                            ("BatteryLifeTime", ctypes.c_ulong),
                            ("BatteryFullLifeTime", ctypes.c_ulong)]
            st = _Power()
            if ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(st)):
                _POWER[1] = st.ACLineStatus == 0          # 0 = the charger is out
        else:
            import glob
            for supply in glob.glob("/sys/class/power_supply/*"):
                try:
                    with open(os.path.join(supply, "type")) as fh:
                        if fh.read().strip() != "Mains":
                            continue
                    with open(os.path.join(supply, "online")) as fh:
                        if fh.read().strip() == "0":
                            _POWER[1] = True
                except OSError:
                    continue
    except Exception:                                    # noqa: BLE001
        _POWER[1] = False
    return _POWER[1]


def frugal_draw() -> bool:
    """Should the program draw as little as it can get away with?

    Any one of three reasons is enough: the display is at the other end of a
    network, the computer is on its battery (and slowing itself down for it), or
    the last scroll was measured slower than the eye needs. The third is what
    makes this fit a machine nobody foresaw - it is measured here, not guessed
    from what the computer calls itself.
    """
    return REMOTE or _SLOW[0] or on_battery()


def _note_frames(times):
    """After an animated scroll: was the computer keeping up?"""
    if len(times) < 4:
        return
    gaps = sorted((times[i] - times[i - 1]) * 1000.0 for i in range(1, len(times)))
    middle = gaps[len(gaps) // 2]
    if middle > SLOW_FRAME_MS:
        _SLOW[0] = True
    elif middle < FAST_FRAME_MS:
        _SLOW[0] = False


_SHIFTS = []


def _note_shift(ms):
    """After a single-step scroll: is the computer fast again?

    Without this the frugal mode would be a one-way door - it does not animate,
    so it would never measure anything to come back from.
    """
    _SHIFTS.append(ms)
    del _SHIFTS[:-5]
    if len(_SHIFTS) == 5 and sorted(_SHIFTS)[2] < FAST_FRAME_MS \
            and not REMOTE and not on_battery():
        _SLOW[0] = False
