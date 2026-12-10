# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
import json, os, re, sys
from math import comb
r=[json.loads(l) for l in open(sys.argv[1])]
pairs=[p for g in r for p in g['pairs']]
for p in pairs:
    p['grp']='S' if p['label']=='success' else ('F' if p['label'].startswith('fail') else 'M')
    m=[int(x) for n in p['notes'] for x in re.findall(r'parowanie końców 3′ (\d+) nt',n)]
    p['end3']=max(m) if m else 0
def fisher(a,b,c,d):
    # two-sided Fisher exact, table [[a,b],[c,d]]
    n=a+b+c+d; r1=a+b; c1=a+c
    def pr(x): return comb(r1,x)*comb(n-r1,c1-x)/comb(n,c1)
    p0=pr(a); lo=max(0,c1-(n-r1)); hi=min(r1,c1)
    return min(1.0,sum(pr(x) for x in range(lo,hi+1) if pr(x)<=p0*(1+1e-9)))
CATS=[
 ("3′ end pairing > 2 nt (restrictive)", lambda p: p['end3']>2),
 ("3′ end pairing ≥ 4 nt", lambda p: p['end3']>=4),
 ("3′ end pairing ≥ 5 nt", lambda p: p['end3']>=5),
 ("3′ end pairing ≥ 6 nt", lambda p: p['end3']>=6),
 ("hairpin > 40 °C", lambda p: any('spinka' in n and '°C' in n for n in p['notes'])),
 ("hairpin > 50 °C", lambda p: (p.get('hairpin') or -99)>50),
 ("dimer > 40 °C", lambda p: (p.get('dimer') or -99)>40),
 ("Primer3 rule notes (any)", lambda p: any('(Primer3)' in n for n in p['notes'])),
 ("no G/C clamp", lambda p: any('brak G/C na końcu' in n for n in p['notes'])),
 ("too many G/C in last 5 nt", lambda p: any('za dużo G/C w ostatnich' in n for n in p['notes'])),
 ("mononucleotide run", lambda p: any('powtórzenie jednego' in n for n in p['notes'])),
 ("Tm difference F/R", lambda p: any('różnica Tm' in n for n in p['notes'])),
 ("binding site in template structure", lambda p: any('strukturze matrycy' in n for n in p['notes'])),
 ("both primers in one exon", lambda p: any('w jednym egzonie' in n for n in p['notes'])),
 ("genome/transcript off-target", lambda p: p['offtarget_status']!='ok'),
 ("not all target variants", lambda p: not p.get('spec_ok')),
 ("no product on any variant", lambda p: any('nie daje produktu' in n for n in p['notes'])),
 ("mismatches to sequence", lambda p: any('niedopasowania' in n for n in p['notes'])),
 ("melt: >1 peak", lambda p: (p.get('melt_peaks') or 0)>1),
 ("recommended by GyraCore", lambda p: p['recommended']),
]
S=[p for p in pairs if p['grp']=='S']; F=[p for p in pairs if p['grp']=='F']
print(f"pairs {len(pairs)}  success {len(S)}  fail {len(F)}  missing {len(pairs)-len(S)-len(F)}")
print(f"{'category':40s} {'succ':>12s} {'fail':>12s}  p")
rows=[]
for name,f in CATS:
    a=sum(1 for p in S if f(p)); c=sum(1 for p in F if f(p))
    pv=fisher(a,len(S)-a,c,len(F)-c)
    rows.append((name,a,len(S),c,len(F),pv))
    print(f"{name:40s} {a:4d} ({100*a/len(S):4.0f}%) {c:4d} ({100*c/len(F):4.0f}%)  {pv:.3g}")
def auc(xs,ys):
    # P(fail value > success value)
    t=0
    for y in ys:
        for x in xs: t+= 1 if y>x else 0.5 if y==x else 0
    return t/(len(xs)*len(ys))
print()
for k in ('end3','hairpin','dimer','end_dimer','site_f','site_r','amp_dg','product_size'):
    xs=[p[k] for p in S if p.get(k) is not None]; ys=[p[k] for p in F if p.get(k) is not None]
    med=lambda v: sorted(v)[len(v)//2]
    print(f"{k:12s} median succ {med(xs):7.2f} fail {med(ys):7.2f}  AUC(fail>succ) {auc(xs,ys):.2f}")
json.dump(rows, open(os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])) or '.',
                                 'chk_summary.json'), 'w'))
