# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
import json,sys,collections,statistics as st
r=[json.loads(l) for l in open(sys.argv[1])]
for m in ('main','pan'):
    xs=[x for x in r if x['mode']==m]
    if not xs: continue
    n=len(xs); rec=[x for x in xs if x['n_rec']>0]; anyp=[x for x in xs if x['n_pairs']>0]
    secs=sorted(x['secs'] for x in xs)
    jk=collections.Counter((x.get('best') or {}).get('junction_kind','—') for x in rec)
    sizes=[x['best']['product_size'] for x in rec]
    multi=[x for x in xs if x['n_tx']>1]; multi_rec=[x for x in multi if x['n_rec']>0]
    print(f"{m}: genes {n}; any pair {len(anyp)} ({len(anyp)/n:.0%}); >=1 recommended {len(rec)} ({len(rec)/n:.0%})")
    print(f"  multi-isoform genes {len(multi)}, with recommended {len(multi_rec)}")
    print(f"  time/gene median {st.median(secs):.0f}s, IQR {secs[n//4]:.0f}-{secs[3*n//4]:.0f}s, max {secs[-1]:.0f}s")
    print(f"  best pair junction {dict(jk)}; amplicon median {st.median(sizes) if sizes else '-'}")
    print(f"  median recommended pairs/gene {st.median(x['n_rec'] for x in xs)}")
    noc=collections.Counter(n_ for x in xs if x['n_rec']==0 for n_ in x['notes'])
    for k,v in noc.most_common(8): print('   ',v,k[:150])
    print('  no-rec genes:',[ (x['gene'],x['n_tx']) for x in xs if x['n_rec']==0])
