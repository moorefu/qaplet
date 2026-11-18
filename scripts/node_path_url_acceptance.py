#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Run identical assertion-only Path/URL fixtures at the public file boundary."""
import argparse,json,platform
from pathlib import Path
from node_buffer_acceptance import identity,run,FLAGS
ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--artifact',type=Path,required=True);p.add_argument('--oracle',type=Path,required=True)
    p.add_argument('--loader',type=Path);p.add_argument('--output-dir',type=Path,required=True)
    p.add_argument('--case',action='append')
    p.add_argument('--product-only',action='store_true',help='Explicit controlled JavaScript hardening scope; does not claim Oracle parity')
    a=p.parse_args();a.output_dir.mkdir(parents=True,exist_ok=False)
    report={'scope':'path-url-controlled-public-intrinsic-hardening' if a.product_only else 'path-url-ordinary-public-file-fixtures','controlled_intrinsic_fixture':a.product_only,'host':platform.platform(),
            'runner':identity(Path(__file__)),'artifact':identity(a.artifact),'oracle':identity(a.oracle),
            'oracle_lock':identity(ROOT/'toolchains/node-oracle.lock.json'),'oracle_flags':FLAGS,'cases':[]}
    for name in a.case or sorted(f.name for f in (ROOT/'tests/fixtures/node-path-url').glob('*') if f.suffix in ('.mjs','.cjs') and not f.name.startswith(('controlled-','host-'))):
        fixture=ROOT/'tests/fixtures/node-path-url'/name
        x=run([*([a.loader] if a.loader else []),a.artifact,'run','--compat=node',fixture],a.output_dir,name+'-qaplet')
        y={'status':'not_run','reason':'Separate controlled public JS hardening case; fixed native Node mutable-query hooks are retained as reference observations'} if a.product_only else run([a.oracle,*FLAGS,fixture],a.output_dir,name+'-oracle')
        passed=x['exit_code']==0 and not x['timed_out'] and x['stdout']['size_bytes']==x['stderr']['size_bytes']==0
        if not a.product_only:passed=passed and y['exit_code']==0 and not y['timed_out'] and y['stdout']['size_bytes']==y['stderr']['size_bytes']==0
        report['cases'].append({'id':'08-'+fixture.stem,'fixture':identity(fixture),'product':x,'oracle':y,'status':'pass' if passed else 'fail'})
    report['status']='pass' if all(c['status']=='pass' for c in report['cases']) else 'fail'
    (a.output_dir/'report.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(report['status']);return 0 if report['status']=='pass' else 1
if __name__=='__main__':raise SystemExit(main())
