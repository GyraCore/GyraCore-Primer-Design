# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GyraCore (see LICENSE)
import os, sys, json, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from gyracore_primer.data import organisms as ho, hf_data
v=ho.list_versions(10090,'Mus musculus')
org=v[0]; print(json.dumps({k:org.get(k) for k in ('slug','release','assembly_name','annotation')}), flush=True)
json.dump(org, open('mouse_org.json','w'))
t=time.time()
f=hf_data.prepare_folder('mouse', False, cb=lambda m,fr: print(f'{fr:.2f} {m}', flush=True), org=org)
print('DONE', round(time.time()-t), json.dumps(f)[:600], flush=True)
