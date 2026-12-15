# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""Running other programs without a console window flashing on the screen.

On Windows every subprocess started from a windowed program opens a console of
its own for as long as it runs. The program calls BLAST+, git, powershell and a
few others, so black windows kept blinking over the user's screen at startup and
during downloads - it looked like something was going wrong, and on a slow
machine the blink lasted long enough to steal the focus.

CREATE_NO_WINDOW stops that. It has to be given at every call, so every call in
the program goes through here instead of using subprocess directly:

    from gyracore_primer.system import proc
    proc.run([...], capture_output=True, text=True)
    proc.popen([...], stdin=proc.PIPE)

On Linux and macOS the flag does not exist and nothing changes.
"""
import subprocess
import sys

#: re-exported so that a caller needs no second import
PIPE = subprocess.PIPE
DEVNULL = subprocess.DEVNULL
STDOUT = subprocess.STDOUT
CalledProcessError = subprocess.CalledProcessError
TimeoutExpired = subprocess.TimeoutExpired

#: 0 everywhere but on Windows, where it hides the console of the child process
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0


def _hidden(kw: dict) -> dict:
    """Adds the flag, without overriding a caller that set its own."""
    if NO_WINDOW and "creationflags" not in kw:
        kw["creationflags"] = NO_WINDOW
    return kw


def run(cmd, **kw):
    """subprocess.run with no console window."""
    return subprocess.run(cmd, **_hidden(kw))


def popen(cmd, **kw):
    """subprocess.Popen with no console window."""
    return subprocess.Popen(cmd, **_hidden(kw))


def check_output(cmd, **kw):
    """subprocess.check_output with no console window."""
    return subprocess.check_output(cmd, **_hidden(kw))
