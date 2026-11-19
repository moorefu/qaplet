#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Assertion-only identical files: public CLI versus the fixed original Node."""
import argparse
import json
import os
from pathlib import Path
from node_buffer_acceptance import FLAGS,NODE_ENVIRONMENT_VARIABLES,identity,run
ROOT=Path(__file__).resolve().parents[1]
CASES=('sync.cjs','async.cjs','executor.cjs','then.cjs','await.mjs','async-generator.cjs','nested.cjs','listener-order.cjs',
       'listener-nested.cjs','listener-code.cjs','listener-throw.cjs','exit-code.cjs','exit-descriptors.cjs','exit-invalid.cjs','exit-null.cjs','exit-no-argument.cjs','exit-undefined.cjs','exit-signed.cjs',
       'listener-uncaught.cjs','ordinary.cjs','tla.mjs','dynamic.mjs','generator-await.cjs','queued.cjs','environment.cjs','warning-callback.cjs','tick.cjs','microtask.cjs')
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--artifact',type=Path,required=True);p.add_argument('--oracle',type=Path,required=True)
    p.add_argument('--loader',type=Path);p.add_argument('--output-dir',type=Path,required=True);a=p.parse_args();a.output_dir.mkdir(parents=True,exist_ok=False)
    report={'scope':'strong process exit public CLI / original fixed Oracle','artifact':identity(a.artifact),'oracle':identity(a.oracle),
        'oracle_flags':FLAGS,'cleared_environment_variables':{k:os.environ.get(k) for k in NODE_ENVIRONMENT_VARIABLES},'cases':[]}
    for name in CASES:
        fixture=ROOT/'tests/fixtures/node-exit'/name
        product=run([*([a.loader] if a.loader else []),a.artifact,'run','--compat=node',fixture],a.output_dir,name+'-product')
        oracle=run([a.oracle,*FLAGS,fixture],a.output_dir,name+'-oracle')
        passed=all(not v['timed_out'] and not v['stdout']['size_bytes'] and (bool(v['stderr']['size_bytes']) if name=='listener-uncaught.cjs' else not v['stderr']['size_bytes']) for v in (product,oracle)) and product['exit_code']==oracle['exit_code']
        report['cases'].append({'id':'19-'+name,'fixture':identity(fixture),'product':product,'oracle':oracle,'status':'pass' if passed else 'fail'})
    report['status']='pass' if all(v['status']=='pass' for v in report['cases']) else 'fail'
    (a.output_dir/'report.json').write_bytes((json.dumps(report,indent=2)+'\n').encode());print(report['status']);return report['status']!='pass'
if __name__=='__main__':raise SystemExit(main())
