#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Add the selected provider declarations without promoting execution claims."""
import json
from pathlib import Path
from node_path_url_types import IMPLEMENTED
ROOT=Path(__file__).resolve().parents[1]
def main():
    file=ROOT/'compat/matrix.json';m=json.loads(file.read_bytes())
    for b in m['builtins']:
        if b['id'] in ('node:path','node:path/posix','node:path/win32'):b.update(registered=True,provider='path')
    if not any(c['id']=='08-path-normalize' for c in m['cases']):
        m['cases'].append({'id':'08-path-normalize','source':'tests/fixtures/node-path-url/path-normalize.mjs','seam':'public file CLI and unchanged fixed Node Oracle'})
    m['entries']=[e for e in m['entries'] if not e['id'].startswith('08-')]
    for (module,name),(shape,declaration) in IMPLEMENTED.items():
        m['entries'].append({'id':'08-'+module[5:].replace('/','-')+'-'+name,'module':module,'dimension':'export','path':name,
          'modes':['node'],'profiles':['qaplet-node-initial'],'platforms':['all'],'status':'partial','execution':'not_run',
          'shape':shape,'callable':shape=='function','declaration':declaration,'cases':['08-path-normalize'],
          'difference':'Selected lexical Path surface. UTF-8 path limit is enforced; current instance cwd and per-drive view are private native state. Platform execution remains case-specific.','evidence':[]})
    file.write_text(json.dumps(m,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')
if __name__=='__main__':main()
