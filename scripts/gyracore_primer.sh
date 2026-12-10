#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
# GyraCore Primer Design - starting the program window on Linux.
# (On Windows: scripts/start_gyracore.ps1 or  py main.py  - everything on Windows;
#  the mode that computed in WSL was removed in 3.10.3.)
# On the first run it creates a Python environment in
# ~/.local/share/gyracore-primer/venv and installs the packages.
#   --setup-only  prepare the environment only, without opening the window
# Missing system tools (BLAST+) can be installed from inside the program
# (the "Environment" page).
set -u
cd "$(dirname "$(dirname "$(readlink -f "$0")")")" || exit 1   # the program folder (above scripts/)

say() { printf '\033[1;36m[GyraCore]\033[0m %s\n' "$*"; }

if ! command -v python3 >/dev/null 2>&1; then
  say "Brak python3. Zainstaluj:  sudo apt install python3 python3-venv python3-tk"
  exit 1
fi

if ! python3 -c "import tkinter" >/dev/null 2>&1 || ! python3 -c "import venv, ensurepip" >/dev/null 2>&1; then
  say "Brakuje pakietów systemowych: python3-tk / python3-venv (okna programu i środowisko .venv)."
  read -r -p "Zainstalować teraz przez sudo apt? [T/n] " ans
  case "${ans:-T}" in
    n|N) say "Bez nich program nie uruchomi się."; exit 1 ;;
    *) sudo apt-get update && sudo apt-get install -y python3-tk python3-venv python3-pip || exit 1 ;;
  esac
fi

VENV="${GYRACORE_VENV:-$HOME/.local/share/gyracore-primer/venv}"
if [ ! -x "$VENV/bin/python" ]; then
  say "Tworzę środowisko Pythona w $VENV (jednorazowo)…"
  mkdir -p "$(dirname "$VENV")"
  python3 -m venv "$VENV" || { say "Nie udało się utworzyć środowiska"; exit 1; }
fi

if [ -f "$VENV/.zainstalowano" ] && [ ! -f "$VENV/.installed" ]; then
  mv "$VENV/.zainstalowano" "$VENV/.installed" 2>/dev/null || true
fi
if [ ! -f "$VENV/.installed" ]; then
  say "Instaluję pakiety Pythona (jednorazowo, kilka minut)…"
  if "$VENV/bin/python" -m pip install --upgrade pip >/dev/null && \
     "$VENV/bin/python" -m pip install -r requirements.txt; then
    date > "$VENV/.installed"
  else
    say "Część pakietów nie zainstalowała się — program pokaże, czego brakuje."
  fi
fi

if [ "${1:-}" = "--setup-only" ]; then
  say "Gotowe."
  exit 0
fi
exec "$VENV/bin/python" main.py "$@"
