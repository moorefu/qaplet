#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Actual package aliases and recoverable metadata read errors; no simulated OS success."""
import argparse,csv,io,json,os,tempfile,threading,time
from pathlib import Path
from node_package_acceptance import run
from node_buffer_acceptance import identity,FLAGS

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--artifact',type=Path,required=True);p.add_argument('--oracle',type=Path,required=True);p.add_argument('--loader',type=Path);p.add_argument('--output-dir',type=Path,required=True);a=p.parse_args();out=a.output_dir.resolve();out.mkdir(parents=True,exist_ok=False)
 fixture=out/'fixture'if os.name=='nt'else Path(tempfile.mkdtemp(prefix='qaplet-package-os-',dir='/tmp'));fixture.mkdir(exist_ok=True);(fixture/'node_modules').mkdir();(fixture/'real').mkdir();(fixture/'node_modules/denied').mkdir()
 sources={
 'package.json':'{}\n',
 'real/package.json':'{"exports":{"require":"./cjs.cjs","import":"./esm.mjs"}}\n',
 'real/cjs.cjs':"module.exports={ordinal:globalThis.aliasRuns=(globalThis.aliasRuns||0)+1,filename:__filename};\n",
 'real/esm.mjs':"export const ordinal=globalThis.aliasRuns=(globalThis.aliasRuns||0)+1;export const filename=import.meta.filename;\n",
 'alias.cjs':"const a=require('alias'),b=require('./real/cjs.cjs');if(a!==b||a.ordinal!==1||!a.filename.replaceAll('\\\\','/').endsWith('/real/cjs.cjs')||require.resolve('alias')!==require.resolve('./real/cjs.cjs'))throw Error('canonical package CJS identity');\n",
 'alias.mjs':"const a=await import('alias'),b=await import('./real/esm.mjs');if(a!==b||a.ordinal!==1||!a.filename.replaceAll('\\\\','/').endsWith('/real/esm.mjs'))throw Error('canonical package ESM identity');\n",
 'broken.cjs':"let e;try{require('broken')}catch(error){e=error}if(!(e instanceof Error)||e.code!=='MODULE_NOT_FOUND'||e.requireStack[0]!==__filename)throw Error('actual broken package alias');\n",
 'broken.mjs':"let e;try{await import('broken')}catch(error){e=error}if(!(e instanceof Error)||e.code!=='ERR_MODULE_NOT_FOUND')throw Error('actual broken package alias');\n",
 'file-alias-driver.mjs':"const a=await import('./file-alias.mjs?shared#id'),b=await import('./real/esm.mjs?shared#id');if(a!==b||a.ordinal!==1)throw Error('actual file alias');\n",
 'node_modules/denied/package.json':'{"exports":{"require":"./cjs.cjs","import":"./esm.mjs"}}\n',
 'node_modules/denied/cjs.cjs':"globalThis.deniedBody=(globalThis.deniedBody||0)+1;module.exports=42;\n",
 'node_modules/denied/esm.mjs':"globalThis.deniedBody=(globalThis.deniedBody||0)+1;export const value=43;\n",
 'permission.cjs':"const fs=require('node:fs');let first;try{require('denied')}catch(e){first=e}if(!(first instanceof Error)||first.code!=='ERR_INVALID_PACKAGE_CONFIG'||globalThis.deniedBody!==undefined)throw Error('actual denied configuration');for(const key of ['errno','syscall','path','dest'])if(first[key]!==undefined)throw Error('configuration fields');fs.writeFileSync(__dirname+'/permission-ready','ready');let loaded=false;for(let i=0;i<100000;++i){try{if(require('denied')!==42||globalThis.deniedBody!==1)throw Error('body');loaded=true;break}catch(e){if(e.code!=='ERR_INVALID_PACKAGE_CONFIG')throw e}}if(!loaded)throw Error('read-error retry did not recover');\n",
 'permission.mjs':"import fs from'node:fs';let first;try{await import('denied')}catch(e){first=e}if(!(first instanceof Error)||first.code!=='ERR_INVALID_PACKAGE_CONFIG'||globalThis.deniedBody!==undefined)throw Error('actual denied configuration');for(const key of ['errno','syscall','path','dest'])if(first[key]!==undefined)throw Error('configuration fields');fs.writeFileSync(new URL('./permission-ready',import.meta.url),'ready');let loaded=false;for(let i=0;i<100000;++i){try{if((await import('denied')).value!==43||globalThis.deniedBody!==1)throw Error('body');loaded=true;break}catch(e){if(e.code!=='ERR_INVALID_PACKAGE_CONFIG')throw e}}if(!loaded)throw Error('read-error retry did not recover');\n"}
 for name,text in sources.items():(fixture/name).write_text(text,encoding='utf-8',newline='\n')
 retained=out/'retained-fixtures';retained.mkdir()
 for name in sources:
  path=retained/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes((fixture/name).read_bytes())
 report=dict(scope='13 actual OS package aliases and same-runtime denied metadata repair',runner=identity(__file__),artifact=identity(a.artifact),oracle=identity(a.oracle),flags=FLAGS,fixture_root=str(fixture),inputs=[identity(p)for p in sorted(retained.rglob('*'))if p.is_file()],cases=[],commands=[],not_run=[])
 def command(name,argv):
  row=run(argv,out,name);report['commands'].append(row)
  if row['exit_code']or row['timed_out']:raise RuntimeError('OS fixture command failed '+name)
  return row
 def alias(link,target,name):
  try:os.symlink(target,link,target_is_directory=True);return dict(kind='symlink',link=str(link),target=str(target))
  except OSError as e:
   if os.name!='nt' or getattr(e,'winerror',None)!=1314:raise
   row=command(name,['cmd','/c','mklink','/J',link,target]);return dict(kind='junction',link=str(link),target=str(target),original_symlink_winerror=e.winerror,command=row)
 report['directory_alias']=alias(fixture/'node_modules/alias',fixture/'real','junction-alias');report['broken_alias']=alias(fixture/'node_modules/broken',fixture/'absent-target','junction-broken')
 if(fixture/'node_modules/alias').resolve()!=(fixture/'real').resolve():raise RuntimeError('Alias did not route to actual target')
 names=['alias.cjs','alias.mjs','broken.cjs','broken.mjs']
 try:os.symlink(fixture/'real/esm.mjs',fixture/'file-alias.mjs');names.append('file-alias-driver.mjs')
 except OSError as e:
  if os.name!='nt' or getattr(e,'winerror',None)!=1314:raise
  report['not_run'].append(dict(id='file-alias',optional=True,reason=str(e),winerror=e.winerror))
 def execute(name,entry):
  x=run([*([a.loader]if a.loader else[]),a.artifact,'run','--compat=node',entry],out,name+'-product');y=run([a.oracle,*FLAGS,entry],out,name+'-oracle')
  ok=lambda r:r['exit_code']==0 and r['reaped']and not r['timed_out']and not r['stdout']['size_bytes']and not r['stderr']['size_bytes']
  report['cases'].append(dict(id=name,fixture=identity(entry),product=x,oracle=y,status='pass'if ok(x)and ok(y)else'fail'))
 for name in names:execute(name,fixture/name)
 blocked=fixture/'node_modules/denied/package.json';sid=None
 if os.name=='nt':
  row=command('current-user',['whoami','/user','/fo','csv','/nh']);sid=next(csv.reader(io.StringIO(Path(row['stdout']['path']).read_text())))[1]
 def permission(deny,label):
  if os.name=='nt':command(label,['icacls',blocked,*(['/deny','*'+sid+':(RD)']if deny else['/remove:d','*'+sid])])
  else:blocked.chmod(0 if deny else 0o600)
 permission_cases=['permission.cjs','permission.mjs']
 expected_configuration=sources['node_modules/denied/package.json'].encode()
 report['permissions_restored']=None
 if os.name!='nt'and os.geteuid()==0:
  for name in permission_cases:report['not_run'].append(dict(id=name,optional=False,reason='Actual root context cannot prove read denial'))
 else:
  restored=[]
  for name in permission_cases:
   rows=[]
   for kind,argv in [('product', [*([a.loader]if a.loader else[]),a.artifact,'run','--compat=node',fixture/name]),('oracle',[a.oracle,*FLAGS,fixture/name])]:
    label=name+'-'+kind;ready=fixture/'permission-ready';ready.unlink(missing_ok=True);permission(True,label+'-deny');errors=[];observed=[]
    try:
     try:blocked.read_bytes();raise RuntimeError('Actual read denial was not established')
     except PermissionError as e:denial=dict(errno=e.errno,winerror=getattr(e,'winerror',None))
     def restore():
      try:
       end=time.monotonic()+10
       while not ready.is_file()and time.monotonic()<end:time.sleep(.005)
       if not ready.is_file():raise RuntimeError('Child did not publish permission failure marker')
       marker=identity(ready)
       permission(False,label+'-restore')
       if blocked.read_bytes()!=expected_configuration:raise RuntimeError('Restored configuration bytes differ')
       observed.append(dict(marker=marker,configuration=identity(blocked)))
      except Exception as e:errors.append(str(e))
     worker=threading.Thread(target=restore);worker.start();row=run(argv,out,label);worker.join(timeout=12)
     if worker.is_alive():raise RuntimeError('Restoration observer did not exit')
     row.update(actual_denial=denial,restoration_observed=observed,observer_errors=errors);rows.append(row)
    finally:permission(False,label+'-final-restore')
   ok=lambda r:r['exit_code']==0 and r['reaped']and not r['timed_out']and not r['stdout']['size_bytes']and not r['stderr']['size_bytes']and len(r['restoration_observed'])==1 and not r['observer_errors']
   report['cases'].append(dict(id=name,fixture=identity(fixture/name),product=rows[0],oracle=rows[1],status='pass'if all(map(ok,rows))else'fail'))
   restored.extend(len(row['restoration_observed'])==1 and not row['observer_errors'] for row in rows)
  report['permissions_restored']=all(restored) and blocked.read_bytes()==expected_configuration
 if any(c['status']=='fail'for c in report['cases'])or report['permissions_restored'] is False:report['status']='fail'
 elif any(not case['optional'] for case in report['not_run']):report['status']='partial'
 else:report['status']='pass'
 (out/'report.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n')
 print(report['status']);return 0 if report['status']=='pass'else 1
if __name__=='__main__':raise SystemExit(main())
