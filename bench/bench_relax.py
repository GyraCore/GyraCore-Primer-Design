# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""Benchmark 3: the main variant, the strict profile, with ONLY the 3′ end rule
changed (<= 3 nt, Watson-Crick pairs only, as in the Primer3 default) - for the
genes with no recommendation."""
import sys, json, time, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from gyracore_primer.engine import design as eng
org = json.load(open('mouse_org.json'))
eng.set_log_callback(lambda l: None)
base = [json.loads(l) for l in open('des_results.jsonl')]
genes = [x['gene'] for x in base if x['mode'] == 'main']
out_p = sys.argv[1]
done = {json.loads(l)['gene'] for l in open(out_p)} if os.path.exists(out_p) else set()
out = open(out_p, 'a')
for g in genes:
    if g in done:
        continue
    t = time.time(); od = "des_relax"
    a = eng.default_args(mode="main", profile="restrykcyjny", outdir=od,
        blast_db="mouse/blast/GCF_000001635.27_GRCm39_rna", blast_genome_db=None,
        no_blast=False, blast_threads=4, ignore_predicted=False, snp_check=False,
        probe=False, local_db="mouse/refseq_rna.sqlite", organism="Mus musculus",
        taxid=10090, data_org=org, data_version="RefSeq GRCm39 (benchmark)", lang="pl",
        max_3prime_pairs=3, count_wobble=False)
    try:
        eng.run_batch([(g, None)], a)
        d = json.load(open(f"{od}/{g}/primers.json"))
        pairs = d.get("pairs") or []
        rec = [p for p in pairs if p.get("recommended")]
        row = {"mode": "main_relax3", "gene": g, "secs": round(time.time() - t, 1),
               "n_pairs": len(pairs), "n_rec": len(rec), "n_tx": d.get("n_transcripts"),
               "status": d.get("status"),
               "best": None if not pairs else {k: pairs[0].get(k) for k in (
                   "recommended", "product_size", "offtarget_status", "junction_kind",
                   "spec_ok", "melt_tm", "left_seq", "right_seq")}}
    except Exception as e:
        row = {"mode": "main_relax3", "gene": g, "secs": round(time.time() - t, 1),
               "error": f"{type(e).__name__}: {e}"}
    out.write(json.dumps(row) + "\n"); out.flush()
    print(g, row.get("secs"), row.get("n_rec"), row.get("error", ""), flush=True)
print("RELAXDONE", flush=True)
