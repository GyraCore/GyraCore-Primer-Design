# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""Benchmark 2: design for a random sample of mouse genes (both strategies)."""
import sys, json, time, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from gyracore_primer.engine import design as eng
org = json.load(open('mouse_org.json'))
eng.set_log_callback(lambda l: None)
genes = [l.strip() for l in open(sys.argv[1]) if l.strip()][:int(sys.argv[3])]
out = open(sys.argv[2], "a")
import os as _os
done = set()
if _os.path.getsize(sys.argv[2]):
    done = {(json.loads(l)["mode"], json.loads(l)["gene"]) for l in open(sys.argv[2])}
for mode in ("main", "pan"):
    for g in genes:
        if (mode, g) in done:
            continue
        t = time.time()
        od = f"des_{mode}"
        a = eng.default_args(mode=mode, profile="restrykcyjny", outdir=od,
            blast_db="mouse/blast/GCF_000001635.27_GRCm39_rna", blast_genome_db=None,
            no_blast=False, blast_threads=4, ignore_predicted=False, snp_check=False,
            probe=False, local_db="mouse/refseq_rna.sqlite", organism="Mus musculus",
            taxid=10090, data_org=org, data_version="RefSeq GRCm39 (benchmark)", lang="pl")
        try:
            eng.run_batch([(g, None)], a)
            d = json.load(open(f"{od}/{g}/primers.json"))
            pairs = d.get("pairs") or []
            rec = [p for p in pairs if p.get("recommended")]
            row = {"mode": mode, "gene": g, "secs": round(time.time() - t, 1),
                   "n_pairs": len(pairs), "n_rec": len(rec),
                   "n_tx": len(d.get("transcripts") or []) or d.get("n_transcripts"),
                   "notes": (d.get("notes") or [])[:6],
                   "best": None if not pairs else {k: pairs[0].get(k) for k in (
                       "recommended", "product_size", "offtarget_status", "junction_kind",
                       "spec_ok", "melt_tm", "left_seq", "right_seq")}}
        except Exception as e:
            row = {"mode": mode, "gene": g, "secs": round(time.time() - t, 1),
                   "error": f"{type(e).__name__}: {e}"}
        out.write(json.dumps(row) + "\n"); out.flush()
        print(mode, g, row.get("secs"), row.get("n_rec"), row.get("error", ""), flush=True)
