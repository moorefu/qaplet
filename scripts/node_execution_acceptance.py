#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Assertion-only public execution fixtures, identical on fixed Node and Qaplet."""
import argparse,json,os,platform
from pathlib import Path
from node_buffer_acceptance import FLAGS,NODE_ENVIRONMENT_VARIABLES,identity,run
from node_oracle import oracle_binary
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--artifact',type=Path,required=True);p.add_argument('--oracle',type=Path,required=True);p.add_argument('--loader',type=Path);p.add_argument('--output-dir',type=Path,required=True);p.add_argument('--case',action='append');a=p.parse_args();a.output_dir.mkdir(parents=True,exist_ok=False)
 target='win-x64' if os.name=='nt' else 'linux-x64';lock=json.loads((ROOT/'toolchains/node-oracle.lock.json').read_text(encoding='utf-8'));binary,archive,executable=oracle_binary(a.oracle.resolve().parents[2],target,lock)
 if identity(a.oracle)['sha256']!=executable['sha256'] or FLAGS!=lock['flags']:raise ValueError('Fixed original Oracle/profile required')
 sentinels={key:'qaplet-execution-sentinel-'+key for key in NODE_ENVIRONMENT_VARIABLES};environment=dict(os.environ,**sentinels)
 report={'scope':'18-execution-public-cli','runner':identity(Path(__file__)),'artifact':identity(a.artifact),'oracle':identity(a.oracle),'oracle_flags':FLAGS,'oracle_original_archive':archive,'oracle_original_executable':executable,'oracle_lock':identity(ROOT/'toolchains/node-oracle.lock.json'),'environment_sentinels_before_sanitizing':sentinels,'cleared_environment_variables':list(NODE_ENVIRONMENT_VARIABLES),'host':platform.platform(),'cases':[]}
 for name in a.case or ['performance.cjs','performance.mjs','performance-shape.cjs']:
  fixture=ROOT/'tests/fixtures/node-execution'/name
  product=run([*([a.loader] if a.loader else []),a.artifact,'run','--compat=node',fixture],a.output_dir,name+'-product',env=environment)
  oracle=run([a.oracle,*FLAGS,fixture],a.output_dir,name+'-oracle',env=environment)
  passed=all(x['exit_code']==0 and not x['timed_out'] and not x['stdout']['size_bytes'] and not x['stderr']['size_bytes'] for x in (product,oracle))
  report['cases'].append({'id':'18-'+name,'fixture':identity(fixture),'product':product,'oracle':oracle,'status':'pass' if passed else 'fail'})
 report['status']='pass' if all(c['status']=='pass' for c in report['cases']) else 'fail';(a.output_dir/'report.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');print(report['status']);return 0 if report['status']=='pass' else 1
if __name__=='__main__':raise SystemExit(main())
