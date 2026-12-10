# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""Benchmark 1: scoring the validated PrimerBank pairs (mouse) with the program's check mode.
The PrimerBank label (product sequencing + BLAST): pos1 = success;
pos>1 = the product is not the first hit (a BLAST failure); missing = no result."""
import sys, json, time, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from gyracore_primer.engine import design as eng
org = json.load(open('mouse_org.json'))
def args(outdir, mode):
    return eng.default_args(mode=mode, profile="restrykcyjny", outdir=outdir,
        blast_db="mouse/blast/GCF_000001635.27_GRCm39_rna", blast_genome_db=None, no_blast=False,
        blast_threads=4, ignore_predicted=False, snp_check=False, probe=False,
        local_db="mouse/refseq_rna.sqlite", organism="Mus musculus", taxid=10090, data_org=org,
        data_version="RefSeq GRCm39 RS_2024_02 (benchmark)", lang="pl")
eng.set_log_callback(lambda l: None)
recs = [json.loads(l) for l in open(sys.argv[1])]
out = open(sys.argv[2], "a")
done = {json.loads(l)["gene"] for l in open(sys.argv[2])} if os.path.getsize(sys.argv[2]) else set()
for r in recs:
    vals = [v for v in r["validated"]]
    if not vals or r["query"] in done:
        continue
    seqs = {p["id"]: p for p in r["pairs"]}
    chk = []
    for v in vals:
        p = seqs.get(v["id"])
        if p:
            chk.append({"F": p["F"], "R": p["R"], "name": v["id"]})
    if not chk:
        continue
    t = time.time()
    od = f"chk/{r['query']}"
    try:
        eng.run_batch([(r["query"], None, {"check": chk})], args(od, "pan"))
        d = json.load(open(f"{od}/{r['query']}/primers.json"))
    except Exception as e:
        out.write(json.dumps({"gene": r["query"], "error": f"{type(e).__name__}: {e}"}) + "\n")
        out.flush(); continue
    res = []
    for p in d.get("pairs") or []:
        if not p.get("user_pair"):
            continue
        v = next((x for x in vals if x["id"] == p.get("user_name")), None)
        res.append({"id": p.get("user_name"), "label": None if v is None else
                    ("success" if v["blast_pos"] == "1" else
                     "missing" if v["blast_missing"] else f"fail_pos{v['blast_pos']}"),
                    "recommended": p.get("recommended"), "notes": p.get("user_notes"),
                    "offtarget_status": p.get("offtarget_status"),
                    "offtargets": p.get("offtargets"), "spec_text": p.get("spec_text"),
                    "spec_ok": p.get("spec_ok"), "product_size": p.get("product_size"),
                    "pb_amp": seqs[p.get("user_name")]["amp"] if p.get("user_name") in seqs else None,
                    "melt_peaks": len(p.get("melt_peaks") or []),
                    "hairpin": max(p.get("left_hairpin_tm") or 0, p.get("right_hairpin_tm") or 0),
                    "dimer": max(p.get("left_homodimer_tm") or 0, p.get("right_homodimer_tm") or 0,
                                 p.get("heterodimer_tm") or 0),
                    "end_dimer": p.get("end_dimer_tm"),
                    "site_f": p.get("site_pair_prob_f"), "site_r": p.get("site_pair_prob_r"),
                    "amp_dg": p.get("amp_dg")})
    out.write(json.dumps({"gene": r["query"], "secs": round(time.time() - t, 1),
                          "main": d.get("main_accession"), "pairs": res}) + "\n")
    out.flush()
    print(r["query"], round(time.time() - t, 1), [(x["id"], x["label"], x["recommended"]) for x in res], flush=True)
