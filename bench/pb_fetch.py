# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
"""PrimerBank: the validated pairs (mouse) for a list of symbols. Result: pb_pairs.jsonl"""
import sys, re, json, time, html, urllib.request, urllib.parse, os
BASE = "https://pga.mgh.harvard.edu"
UA = {"User-Agent": "GyraCore-benchmark/1.0 (research; low request rate)"}
def get(url, data=None):
    for i in range(4):
        try:
            req = urllib.request.Request(url, data=data, headers=UA)
            return urllib.request.urlopen(req, timeout=60).read().decode("utf-8", "replace")
        except Exception:                                    # noqa: BLE001
            time.sleep(3 * (i + 1))
    return ""
def text(h):
    s = re.sub(r"<[^>]+>", " ", h); s = html.unescape(s); return re.sub(r"\s+", " ", s)
out = open(sys.argv[2], "a")
done = set()
if os.path.exists(sys.argv[2]):
    for l in open(sys.argv[2]):
        try: done.add(json.loads(l)["query"])
        except Exception: pass
for sym in [l.strip() for l in open(sys.argv[1]) if l.strip()]:
    if sym in done: continue
    data = urllib.parse.urlencode({"selectBox": "NCBI Gene Symbol", "species": "Mouse",
                                   "searchBox": sym, "Submit": "Submit"}).encode()
    h = get(BASE + "/cgi-bin/primerbank/new_search2.cgi", data); time.sleep(1.2)
    t = text(h)
    rec = {"query": sym, "pairs": []}
    # bloki par: "PrimerBank ID X Amplicon Size N ... Forward Primer SEQ len tm loc Reverse Primer SEQ ..."
    for m in re.finditer(r"PrimerBank ID (\S+) Amplicon Size (\d+) .*?Forward Primer ([ACGT]+) (\d+) ([\d.]+) (\S+) Reverse Primer ([ACGT]+) (\d+) ([\d.]+) (\S+)", t):
        rec["pairs"].append({"id": m.group(1), "amp": int(m.group(2)), "F": m.group(3),
                             "R": m.group(7), "tmF": float(m.group(5)), "tmR": float(m.group(9))})
    acc = re.search(r"GenBank Accession (\S+)", t)
    gid = re.search(r"NCBI GeneID (\d+)", t)
    rec["acc"] = acc.group(1) if acc else ""
    rec["gene_id"] = gid.group(1) if gid else ""
    vids = re.findall(r"primerPairId=([0-9A-Za-z]+)", h)
    rec["validated"] = []
    for vid in dict.fromkeys(vids):
        v = text(get(f"{BASE}/rtpcr/displayResult.do?v=2&primerPairId={vid}")); time.sleep(1.2)
        i = v.find("PrimerBank Page for")
        mm = re.search(r"Match position of the expected sequence/No\. of Blast Matches: (\S+) of (\d+)", v)
        rec["validated"].append({"id": vid, "head": v[i:i+120],
                                 "blast_pos": mm.group(1) if mm else None,
                                 "blast_n": int(mm.group(2)) if mm else None,
                                 "blast_missing": "Blast Result missing" in v,
                                 "egel_missing": "EGEL data missing" in v,
                                 "pid": (re.search(r"Percent Identity: ([\d.]+)", v) or [None, None])[1],
                                 "mlen": (re.search(r"Match Length: (\d+)", v) or [None, None])[1]})
    out.write(json.dumps(rec) + "\n"); out.flush()
    print(sym, len(rec["pairs"]), [(x["id"], x["blast_pos"], x["blast_missing"]) for x in rec["validated"]], flush=True)
