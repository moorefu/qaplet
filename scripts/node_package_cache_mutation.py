#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Same public driver for loaded-cache, positive legacy and exports-finalize layers."""
import argparse,json,os,shutil,tempfile,threading,time
from pathlib import Path
from node_package_acceptance import run
from node_buffer_acceptance import identity,FLAGS
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--artifact',type=Path,required=True);p.add_argument('--oracle',type=Path,required=True);p.add_argument('--loader',type=Path);p.add_argument('--output-dir',type=Path,required=True);p.add_argument('--driver',type=Path,default=ROOT/'tests/fixtures/node-package/cache-files-driver.cjs');a=p.parse_args();out=a.output_dir.resolve();out.mkdir(parents=True,exist_ok=False);report=dict(scope='13 actual owned file mutation; same assertion-only CLI/Node driver; independent cache layers',runner=identity(__file__),driver=identity(a.driver),artifact=identity(a.artifact),oracle=identity(a.oracle),flags=FLAGS,cases=[])
 for kind,command in [('product',[*([a.loader]if a.loader else[]),a.artifact,'run','--compat=node']),('oracle',[a.oracle,*FLAGS])]:
  f=out/kind;f.mkdir();(f/'node_modules/cached').mkdir(parents=True);history=f/'history';history.mkdir();events=[];initial={'package.json':'{}','node_modules/cached/package.json':'{"exports":"./a.cjs"}','node_modules/cached/a.cjs':'module.exports={value:60};','priority.js':'module.exports={value:61,ordinal:globalThis.priorityRuns=(globalThis.priorityRuns||0)+1};'}
  for name,body in initial.items():(f/name).write_bytes(body.encode());saved=history/(name.replace('/','-')+'.before');saved.write_bytes(body.encode())
  (f/'entry.cjs').write_bytes(a.driver.read_bytes());inputs=[identity(f/name)for name in [*initial,'entry.cjs']];stop=threading.Event();errors=[]
  def observe():
   try:
    for marker,remove,create,done in [('ready','node_modules/cached/a.cjs',('priority','module.exports={value:62};'),'done'),('ready2','priority.js',None,'done2')]:
     end=time.monotonic()+15
     while not(f/marker).is_file()and not stop.is_set()and time.monotonic()<end:stop.wait(.005)
     if not(f/marker).is_file():return
     target=f/remove
     if not target.resolve().is_relative_to(f.resolve()):raise RuntimeError('Deletion target outside owned fixture')
     before=identity(target);target.unlink();row=dict(marker=identity(f/marker),removed=before)
     if create:
      path=f/create[0];path.write_bytes(create[1].encode());saved=history/'priority-created';saved.write_bytes(path.read_bytes());row['created']=identity(path);row['retained']=identity(saved)
     (f/done).write_text('done',encoding='utf-8',newline='\n');row['completion_path']=str(f/done);events.append(row)
   except Exception as e:errors.append(str(e))
  observer=threading.Thread(target=observe);observer.start()
  try:row=run([*command,f/'entry.cjs'],out,kind)
  finally:stop.set();observer.join(timeout=20)
  if observer.is_alive():raise RuntimeError('Owned mutation observer did not exit')
  # The child has been reaped and the observer joined; no owned reader can
  # retain a Windows share-denying handle to the completion publication.
  for event in events:event['completion']=identity(event.pop('completion_path'))
  passed=row['exit_code']==0 and row['reaped']and not row['timed_out']and not row['stdout']['size_bytes']and not row['stderr']['size_bytes']and len(events)==2 and not errors
  report['cases'].append(dict(id=kind,status='pass'if passed else'fail',inputs=inputs,retained=[identity(p)for p in sorted(history.iterdir())],events=events,observer_errors=errors,command=row))
 report['status']='pass'if all(c['status']=='pass'for c in report['cases'])else'fail';(out/'report.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print(report['status']);return 0 if report['status']=='pass'else 1
if __name__=='__main__':raise SystemExit(main())
