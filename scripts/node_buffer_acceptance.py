#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Execute identical public file fixtures using regular-file stdio routes.

This runner records actual bytes and process results. It makes no claims about
unrun targets, formal M3 gates, or controlled lifecycle/engine probes.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import time

ROOT=Path(__file__).resolve().parent.parent
FLAGS=['--require-module','--no-addons','--unhandled-rejections=throw']
NODE_ENVIRONMENT_VARIABLES = ('NODE_OPTIONS', 'NODE_PATH', 'NODE_EXTRA_CA_CERTS', 'NODE_ICU_DATA')
def node_environment(environment=None):
    return {key: value for key, value in (os.environ if environment is None else environment).items() if key not in NODE_ENVIRONMENT_VARIABLES}

TEXT_CASES=['construction','text','text-codecs','errors','mutable','encoding-cases','intrinsics','identity-cjs.cjs','copy-edges','review-subarray','review-utf16','review-concat','review-from-shadow','review-decoder-options','review-edges','fill-bigint','fill-defaults','fill-overloads','fill-side-effects','fill-encoding-argument','review-codec-private-state','review-decoder-volatile']
NUMERIC_CASES=['numeric-integers','numeric-bigint','numeric-floats','numeric-errors','numeric-receivers','numeric-aliases','numeric-intrinsics','numeric-reference','numeric-coercion']
def identity(path):
    path=Path(path).resolve();data=path.read_bytes()
    return {'path':str(path),'sha256':hashlib.sha256(data).hexdigest(),'size_bytes':len(data)}
def run(command,directory,name,*,env=None,timeout=60):
    stdout=directory/(name+'.stdout');stderr=directory/(name+'.stderr');stdin=directory/(name+'.stdin')
    stdin.write_bytes(b'');started=time.monotonic()
    with stdin.open('rb') as inp,stdout.open('wb') as out,stderr.open('wb') as err:
        try:
            result=subprocess.run([str(a) for a in command],stdin=inp,stdout=out,stderr=err,timeout=timeout,env=node_environment(env))
            code=result.returncode;timed_out=False
        except subprocess.TimeoutExpired:code=None;timed_out=True
    return {'argv':[str(a) for a in command],'exit_code':code,'timed_out':timed_out,
            'environment_profile':'sanitized-explicit' if env is not None else 'sanitized-node-oracle',
            'cleared_environment_variables':list(NODE_ENVIRONMENT_VARIABLES),
            'duration_seconds':time.monotonic()-started,'stdin':identity(stdin),
            'stdout':identity(stdout),'stderr':identity(stderr)}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--artifact',type=Path,required=True);p.add_argument('--oracle',type=Path,required=True)
    p.add_argument('--output-dir',type=Path,required=True);p.add_argument('--loader',type=Path)
    p.add_argument('--case',action='append')
    p.add_argument('--controlled-candidate',action='store_true')
    p.add_argument('--consumer-artifact',type=Path)
    p.add_argument('--consumer-fixture',type=Path)
    a=p.parse_args();a.output_dir.mkdir(parents=True,exist_ok=False)
    report={'scope':'buffer-controlled-selected-input-public-file-fixtures' if a.controlled_candidate else 'buffer-ordinary-public-file-fixtures',
            'controlled_probe':a.controlled_candidate,'consumer_source':identity(Path(__file__)),'host':platform.platform(),
            'artifact':identity(a.artifact),'oracle':identity(a.oracle),'oracle_flags':FLAGS,
            'oracle_lock':identity(ROOT/'toolchains/node-oracle.lock.json'),'cases':[]}
    product=([a.loader] if a.loader else [])+[a.artifact,'run','--compat=node']
    for name in a.case or TEXT_CASES+NUMERIC_CASES:
        fixture=ROOT/'tests/fixtures/node-buffer'/(name if Path(name).suffix else name+'.mjs')
        x=run([*product,fixture],a.output_dir,name+'-qaplet')
        y=run([a.oracle,*FLAGS,fixture],a.output_dir,name+'-oracle')
        passed=x['exit_code']==y['exit_code']==0 and not x['timed_out'] and not y['timed_out']
        passed=passed and x['stdout']['sha256']==y['stdout']['sha256'] and x['stderr']['size_bytes']==y['stderr']['size_bytes']==0
        report['cases'].append({'id':('10-' if name.startswith('numeric-') else '09-')+Path(name).stem,'fixture':identity(fixture),'product':x,'oracle':y,'status':'pass' if passed else 'fail'})
    if a.consumer_artifact:
        if not a.consumer_fixture:raise ValueError('Explicit supplied C consumer fixture required')
        command=run([*([a.loader] if a.loader else []),a.consumer_artifact,a.consumer_fixture],a.output_dir,'public-c')
        stdout=Path(command['stdout']['path']).read_bytes()
        passed=command['exit_code']==0 and not command['timed_out'] and command['stderr']['size_bytes']==0 and stdout.endswith(b'retirement: pass\n')
        report['cases'].append({'id':'09-buffer-public-c','artifact':identity(a.consumer_artifact),'fixture':identity(a.consumer_fixture),
            'product':command,'status':'pass' if passed else 'fail'})
    report['status']='pass' if all(c['status']=='pass' for c in report['cases']) else 'fail'
    (a.output_dir/'report.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(report['status']);return 0 if report['status']=='pass' else 1
if __name__=='__main__':raise SystemExit(main())
