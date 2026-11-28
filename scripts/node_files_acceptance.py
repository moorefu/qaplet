#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Bounded identical assertion-only file cases with normal regular-file stdio."""
import argparse,hashlib,json,os,platform,shutil,subprocess,time,tempfile,stat
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
FLAGS=['--require-module','--no-addons','--unhandled-rejections=throw']
ORACLE_ENVIRONMENT=('NODE_OPTIONS','NODE_PATH','NODE_EXTRA_CA_CERTS','NODE_ICU_DATA')
def identity(p):
 p=Path(p).resolve();data=p.read_bytes();return {'path':str(p),'size_bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
def run(cmd,directory,label,cwd):
 directory.mkdir(parents=True,exist_ok=True);streams=[directory/(label+'.'+k) for k in ('stdin','stdout','stderr')];streams[0].write_bytes(b'')
 env=dict(os.environ)
 for name in ORACLE_ENVIRONMENT:env.pop(name,None)
 start=time.monotonic()
 with streams[0].open('rb') as inp,streams[1].open('wb') as out,streams[2].open('wb') as err:
  try:r=subprocess.run(list(map(str,cmd)),cwd=cwd,env=env,stdin=inp,stdout=out,stderr=err,timeout=30);code=r.returncode;expired=False
  except subprocess.TimeoutExpired:code=None;expired=True
 return {'argv':list(map(str,cmd)),'cwd':str(cwd),'exit_code':code,'timed_out':expired,'reaped':True,'duration_seconds':time.monotonic()-start,'ambient_removed':list(ORACLE_ENVIRONMENT),**{k:identity(p) for k,p in zip(('stdin','stdout','stderr'),streams)}}
def main():
 p=argparse.ArgumentParser();p.add_argument('--artifact',type=Path,required=True);p.add_argument('--oracle',type=Path,required=True);p.add_argument('--output-dir',type=Path,required=True);p.add_argument('--loader',type=Path);p.add_argument('--case',action='append');p.add_argument('--product-only',action='store_true');p.add_argument('--temp-root',type=Path);a=p.parse_args()
 a.output_dir=a.output_dir.resolve();a.output_dir.mkdir(parents=True,exist_ok=False)
 report={'schema':'qaplet.m3.files.public.v1','scope':'ordinary-product-logical-fd-isolation' if a.product_only else 'ordinary-public-file-differential','runner':identity(__file__),'host':{'os':platform.system(),'platform':platform.platform(),'uid':os.getuid() if hasattr(os,'getuid') else None},'artifact':identity(a.artifact),'oracle':identity(a.oracle),'oracle_flags':FLAGS,'ambient_removed':list(ORACLE_ENVIRONMENT),'oracle_lock':identity(ROOT/'toolchains/node-oracle.lock.json'),'cases':[]}
 for name in a.case or ['basic','options']:
  fixture=(ROOT/'tests/fixtures/node-fs'/(name+'.mjs')).resolve();row={'id':'26-'+name,'fixture':identity(fixture)}
  for target,cmd in [('product',[*([a.loader] if a.loader else []),a.artifact,'run','--compat=node',fixture]),*([] if a.product_only else [('oracle',[a.oracle,*FLAGS,fixture])])]:
   cwd=Path(tempfile.mkdtemp(prefix='qaplet-26-'+name+'-'+target+'-',dir=a.temp_root)) if a.temp_root else a.output_dir/(name+'-'+target+'-work')
   cwd.mkdir(exist_ok=True)
   if name=='permissions':
    if platform.system()!='Linux' or os.getuid()==0:raise ValueError('Permissions case requires actual Linux normal UID and native temporary filesystem')
    (cwd/'denied').write_bytes(b'secret');(cwd/'denied').chmod(0);(cwd/'readonly').mkdir();(cwd/'readonly').chmod(0o555)
    if stat.S_IMODE((cwd/'denied').stat().st_mode)!=0:raise ValueError('Temporary filesystem did not preserve permission bits')
   if name=='windows-permissions':
    if platform.system()!='Windows':raise ValueError('Windows permissions case requires actual Windows')
    readonly=cwd/'readonly-file.tmp';readonly.write_bytes(b'seed');readonly.chmod(stat.S_IREAD)
    row[target+'_readonly_setup']={'file':identity(readonly),'mode':oct(stat.S_IMODE(readonly.stat().st_mode))}
   if name=='metadata-permissions':
    if platform.system()!='Linux' or os.getuid()==0:raise ValueError('Metadata permission case requires actual Linux normal UID and native temporary filesystem')
    denied,readonly=cwd/'permission-denied',cwd/'permission-readonly'
    denied.mkdir();readonly.mkdir();(denied/'file').write_bytes(b'private');(readonly/'file').write_bytes(b'kept')
    denied.chmod(0);readonly.chmod(0o555)
    modes=[stat.S_IMODE(path.stat().st_mode) for path in (denied,readonly)]
    if modes!=[0,0o555]:raise ValueError('Temporary filesystem did not preserve directory permission bits')
    row[target+'_permission_setup']={'denied_mode':oct(modes[0]),'readonly_mode':oct(modes[1])}
   row[target]=run(cmd,a.output_dir,name+'-'+target,cwd)
   if name=='permissions':(cwd/'denied').chmod(0o600);(cwd/'readonly').chmod(0o700)
   if name=='windows-permissions':(cwd/'readonly-file.tmp').chmod(stat.S_IREAD|stat.S_IWRITE)
   if name=='metadata-permissions':denied.chmod(0o700);readonly.chmod(0o700)
   retained=a.output_dir/(name+'-'+target+'-retained');shutil.copytree(cwd,retained);row[target]['temporary_to_retained_map']={'temporary':str(cwd),'retained':str(retained)}
   row[target]['created_files']=[{**identity(f),'relative_path':f.relative_to(cwd).as_posix(),'mode':oct(stat.S_IMODE(f.stat().st_mode))} for f in sorted(cwd.rglob('*')) if f.is_file()];shutil.rmtree(cwd);row[target]['owned_case_directory_removed']=not cwd.exists()
  if name=='permissions' and not a.product_only:
   actual=[next((f['mode'] for f in row[t]['created_files'] if f['relative_path']=='mode.tmp'),None) for t in ('product','oracle')]
   row['mode_matches_reference']=actual[0]==actual[1] and actual[0] is not None
  row['status']='pass' if all(row[t]['exit_code']==0 and not row[t]['timed_out'] and row[t]['stdout']['size_bytes']==row[t]['stderr']['size_bytes']==0 for t in ['product']+([] if a.product_only else ['oracle'])) else 'fail'
  if row.get('mode_matches_reference') is False:row['status']='fail'
  report['cases'].append(row)
 report['status']='pass' if all(c['status']=='pass' for c in report['cases']) else 'fail';(a.output_dir/'report.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print(report['status']);return int(report['status']!='pass')
if __name__=='__main__':raise SystemExit(main())
