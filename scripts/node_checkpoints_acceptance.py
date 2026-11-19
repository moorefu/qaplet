#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Assertion-only public checkpoint fixtures with unchanged fixed Node inputs."""
import argparse,json,platform
from pathlib import Path
from node_buffer_acceptance import FLAGS,NODE_ENVIRONMENT_VARIABLES,identity,run
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--artifact',type=Path,required=True);p.add_argument('--oracle',type=Path,required=True);p.add_argument('--loader',type=Path);p.add_argument('--output-dir',type=Path,required=True);p.add_argument('--case',action='append');a=p.parse_args();a.output_dir.mkdir(parents=True,exist_ok=False)
 report={'scope':'16-checkpoints-public-cli','runner':identity(Path(__file__)),'artifact':identity(a.artifact),'oracle':identity(a.oracle),'oracle_flags':FLAGS,'cleared_environment_variables':list(NODE_ENVIRONMENT_VARIABLES),'host':platform.platform(),'cases':[]}
 for name in a.case or ['root-order.cjs','root-order.mjs']:
  fixture=ROOT/'tests/fixtures/node-checkpoints'/name
  product=run([*([a.loader] if a.loader else []),a.artifact,'run','--compat=node',fixture],a.output_dir,name+'-product')
  oracle=run([a.oracle,*FLAGS,fixture],a.output_dir,name+'-oracle')
  passed=all(x['exit_code']==0 and not x['timed_out'] and not x['stdout']['size_bytes'] and not x['stderr']['size_bytes'] for x in (product,oracle))
  report['cases'].append({'id':'16-'+name,'fixture':identity(fixture),'product':product,'oracle':oracle,'status':'pass' if passed else 'fail'})
 report['status']='pass' if all(c['status']=='pass' for c in report['cases']) else 'fail';(a.output_dir/'report.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');print(report['status']);return 0 if report['status']=='pass' else 1
if __name__=='__main__':raise SystemExit(main())
