#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Public assertion-only package fixtures; three actual regular streams, bounded reap."""
import argparse,json,os,platform,signal,stat,subprocess,time
from pathlib import Path
from node_buffer_acceptance import identity,FLAGS,NODE_ENVIRONMENT_VARIABLES,node_environment
ROOT=Path(__file__).resolve().parents[1]
CASES=('entry.cjs','conditions.cjs','conditions.mjs','targets.cjs','targets.mjs','search.cjs','search.mjs','legacy.cjs','legacy.mjs','create-require.mjs')
def run(argv,out,name,environment=None):
 paths=[out/(name+'.'+key)for key in ('stdin','stdout','stderr')];paths[0].write_bytes(b'');started=time.time();timed_out=False
 env=dict(os.environ if environment is None else environment)
 sentinel={key:('--qaplet-package-environment-sentinel'if key=='NODE_OPTIONS'else'QAPLET_PACKAGE_ENVIRONMENT_SENTINEL')for key in NODE_ENVIRONMENT_VARIABLES};env.update(sentinel);env=node_environment(env)
 with paths[0].open('rb')as i,paths[1].open('wb')as o,paths[2].open('wb')as e:
  regular=[stat.S_ISREG(os.fstat(f.fileno()).st_mode)for f in (i,o,e)]
  if not all(regular):raise ValueError("Ordinary input routes must be actual regular files")
  options={'creationflags':subprocess.CREATE_NEW_PROCESS_GROUP}if os.name=='nt'else{'start_new_session':True}
  with subprocess.Popen(list(map(str,argv)),stdin=i,stdout=o,stderr=e,env=env,**options)as child:
   try:child.wait(timeout=30)
   except subprocess.TimeoutExpired:
    timed_out=True
    if os.name=='nt':
     subprocess.run([str(Path(os.environ['SystemRoot'])/'System32/taskkill.exe'),'/PID',str(child.pid),'/T','/F'],capture_output=True,timeout=5)
     if child.poll()is None:child.kill()
    else:os.killpg(child.pid,signal.SIGKILL)
    child.wait(timeout=5)
 return dict(argv=list(map(str,argv)),cwd=str(Path.cwd()),pid=child.pid,reaped=child.returncode is not None,exit_code=child.returncode,timed_out=timed_out,timeout_seconds=30,started_at=started,finished_at=time.time(),stdio='three actual opened regular files explicitly passed to child',parent_fstat_regular=regular,child_fstat_scope='Original Node asserts public fstatSync; Qaplet metadata API belongs to ticket 28 and is not added here',environment_sentinels=sentinel,cleared_environment_variables=list(NODE_ENVIRONMENT_VARIABLES),stdin=identity(paths[0]),stdout=identity(paths[1]),stderr=identity(paths[2]))
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--artifact',type=Path,required=True);p.add_argument('--oracle',type=Path,required=True);p.add_argument('--loader',type=Path);p.add_argument('--output-dir',type=Path,required=True);p.add_argument('--fixture-root',type=Path,default=ROOT/'tests/fixtures/node-package');p.add_argument('--case',action='append');a=p.parse_args();a.output_dir.mkdir(parents=True,exist_ok=False)
 report=dict(scope='13 ordinary public package resolution; unchanged assertion-only fixtures',runner=identity(__file__),host=platform.platform(),artifact=identity(a.artifact),oracle=identity(a.oracle),oracle_flags=FLAGS,oracle_lock=identity(ROOT/'toolchains/node-oracle.lock.json'),inputs=[identity(x)for x in sorted(a.fixture_root.rglob('*'))if x.is_file()],cases=[])
 for name in a.case or CASES:
  f=(a.fixture_root/name).resolve();x=run([*([a.loader]if a.loader else[]),a.artifact,'run','--compat=node',f],a.output_dir,name+'-product');y=run([a.oracle,*FLAGS,f],a.output_dir,name+'-oracle')
  warning='DEP0128'if name=='legacy.cjs'else'DEP0151'if name=='legacy.mjs'else None
  warning_count=2 if name=='legacy.mjs'else 1
  def passed(v):
   stderr=Path(v['stderr']['path']).read_bytes();return v['reaped']and not v['timed_out']and v['exit_code']==0 and not v['stdout']['size_bytes']and (stderr.count(warning.encode())==warning_count if warning else not stderr)
  report['cases'].append(dict(id='13-'+name,fixture=identity(f),product=x,oracle=y,status='pass'if passed(x)and passed(y)else'fail',expected_warning=warning))
 report['status']='pass'if all(x['status']=='pass'for x in report['cases'])else'fail';(a.output_dir/'report.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print(report['status']);return 0 if report['status']=='pass'else 1
if __name__=='__main__':raise SystemExit(main())
