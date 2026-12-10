#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
# Run it in a working folder with the mouse data (mouse/, mouse_org.json, pb_pairs.jsonl);
# the scripts live in the bench/ folder of the repository.
B="$(cd "$(dirname "$0")" && pwd)"
python3 "$B"/bench_check.py pb_pairs.jsonl chk_results.jsonl > bench_check.log 2>&1
python3 "$B"/bench_design.py "$B"/sample300.txt des_results.jsonl 50 > bench_design.log 2>&1
echo ALLDONE >> bench_design.log
