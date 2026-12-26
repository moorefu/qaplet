#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Run identical assertion-only Path/URL fixtures at the public file boundary."""
import argparse,json,os,platform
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
    # This process owns only its child execution environment; no host settings
    # change. Keep the fixed Oracle profile free of injected Node options.
    for key in ('NODE_OPTIONS','NODE_PATH'):os.environ.pop(key,None)
    report={'scope':'path-url-controlled-public-intrinsic-hardening' if a.product_only else 'path-url-ordinary-public-file-fixtures','controlled_intrinsic_fixture':a.product_only,'host':platform.platform(),
            'runner':identity(Path(__file__)),'artifact':identity(a.artifact),'oracle':identity(a.oracle),
            'oracle_lock':identity(ROOT/'toolchains/node-oracle.lock.json'),'oracle_flags':FLAGS,'removed_child_environment':['NODE_OPTIONS','NODE_PATH'],'cases':[]}
    default_cases=sorted(f.name for f in (ROOT/'tests/fixtures/node-path-url').glob('*') if f.suffix in ('.mjs','.cjs') and not f.name.startswith(('controlled-','host-','support-')))
    for name in a.case or default_cases:
        fixture=ROOT/'tests/fixtures/node-path-url'/name
        semantics=name=='m45-proxy-from-env-url-parse.mjs'
        budget=name=='m45-url-parse-budget.mjs'
        if fixture.stem=='windows-current' and platform.system()!='Windows':
            report['cases'].append({'id':'08-windows-current','fixture':identity(fixture),'status':'not_run','required':False,'reason':'Actual Windows C/D/root-relative/UNC fixture is not applicable on this host'});continue
        x=run([*([a.loader] if a.loader else []),a.artifact,'run','--compat=node',fixture],a.output_dir,name+'-qaplet')
        if budget:
            y={'status':'not_run','reason':'ADR 0022 specifies Qaplet-only URL resource limits.'}
        elif a.product_only:
            y={'status':'not_run','reason':'Separate controlled public JS hardening case; fixed native Node mutable-query hooks are retained as reference observations'}
        else:
            flags=[*FLAGS,'--disable-warning=DEP0169'] if semantics else FLAGS
            y=run([a.oracle,*flags,fixture],a.output_dir,name+'-oracle')
        passed=x['exit_code']==0 and not x['timed_out'] and x['stdout']['size_bytes']==x['stderr']['size_bytes']==0
        if not (a.product_only or budget):passed=passed and y['exit_code']==0 and not y['timed_out'] and y['stdout']['size_bytes']==y['stderr']['size_bytes']==0
        report['cases'].append({'id':fixture.stem if semantics or budget else '08-'+fixture.stem,'fixture':identity(fixture),'product':x,'oracle':y,'status':'pass' if passed else 'fail'})
    report['status']='pass' if all(c['status']=='pass' or c['status']=='not_run' and c.get('required') is False for c in report['cases']) else 'fail'
    (a.output_dir/'report.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(report['status']);return 0 if report['status']=='pass' else 1
if __name__=='__main__':raise SystemExit(main())
