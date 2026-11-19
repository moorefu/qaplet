#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compare identical public files using actual OS aliases and permissions."""
import argparse
import csv
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
from node_buffer_acceptance import FLAGS, NODE_ENVIRONMENT_VARIABLES, identity, run


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artifact',type=Path,required=True)
    parser.add_argument('--oracle',type=Path,required=True)
    parser.add_argument('--loader',type=Path)
    parser.add_argument('--output-dir',type=Path,required=True)
    args=parser.parse_args();out=args.output_dir.resolve();out.mkdir(parents=True,exist_ok=False)
    fixture=out/'fixture' if os.name=='nt' else Path(tempfile.mkdtemp(prefix='qaplet-12-os-',dir='/tmp'))
    fixture.mkdir(exist_ok=True);target=fixture/'real';target.mkdir();link=fixture/'linked'
    sources={
        'driver.mjs':"const a=await import('./real/target.mjs?one#part');const b=await import('./linked/target.mjs?one#part');const c=await import('./linked/target.mjs?two#part');if(a!==b||a.ordinal!==1||c.ordinal!==2||!b.filename.replaceAll('\\\\','/').endsWith('/real/target.mjs'))throw Error('realpath complete identity');\n",
        'real/require.cjs':"module.exports=44;\n",
        'canonical-require.cjs':"if(require('./canonical-require.xyz')!==44)throw Error('canonical CJS require target extension');\n",
        'real/unknown.xyz':"globalThis.unknownCanonicalBody=true;export const value=44;\n",
        'canonical-driver.mjs':"if((await import('./canonical-known.xyz')).ordinal!==1)throw Error('known canonical target extension');let error;try{await import('./canonical-unknown.mjs')}catch(e){error=e}if(error?.code!=='ERR_UNKNOWN_FILE_EXTENSION'||!(error instanceof TypeError)||globalThis.unknownCanonicalBody!==undefined)throw Error('unknown canonical target extension');\n",
        'real/target.mjs':"export const ordinal=globalThis.aliasExecutions=(globalThis.aliasExecutions||0)+1;export const filename=import.meta.filename;if(import.meta.main!==false)throw Error('dependency main');\n",
        'real/main.mjs':"if(import.meta.main!==true||!import.meta.filename.replaceAll('\\\\','/').endsWith('/real/main.mjs')||!import.meta.url.includes('/real/main.mjs'))throw Error('main realpath identity');\n",
        'real/main.cjs':"if(typeof require!=='function'||module!==require.main||!__filename.replaceAll('\\\\','/').endsWith('/real/main.cjs'))throw Error('canonical CJS format');\n",
    }
    for name,text in sources.items():(fixture/name).write_text(text,encoding='utf-8',newline='\n')
    report={'scope':'actual-OS-module-files','runner':identity(Path(__file__)),'artifact':identity(args.artifact),'oracle':identity(args.oracle),'flags':FLAGS,'cleared_environment_variables':list(NODE_ENVIRONMENT_VARIABLES),'fixture_root':str(fixture),'cases':[],'inputs':[],'not_run':[]}
    try:os.symlink(target,link,target_is_directory=True);report['directory_alias']='symbolic link'
    except OSError as error:
        if os.name!='nt':raise
        if not target.resolve().is_relative_to(fixture.resolve()):raise ValueError('Junction target outside owned fixture')
        argv=['cmd','/c','mklink','/J',str(link),str(target)]
        result=subprocess.run(argv,capture_output=True,timeout=10)
        (out/'junction.stdout').write_bytes(result.stdout);(out/'junction.stderr').write_bytes(result.stderr)
        report['junction']={'argv':argv,'exit_code':result.returncode,'symlink_winerror':error.winerror}
        if result.returncode:raise ValueError('Actual Windows junction creation failed')
        report['directory_alias']='Windows directory junction'
    if link.resolve()!=target.resolve():raise ValueError('OS alias does not resolve to the actual target')
    cases=[('directory-alias',fixture/'driver.mjs'),('main-through-directory-alias',link/'main.mjs')]
    for name,destination in [('main-file-symlink.mjs',target/'main.mjs'),('canonical-cjs.mjs',target/'main.cjs'),('canonical-esm.cjs',target/'main.mjs')]:
        path=fixture/name
        try:os.symlink(destination,path);cases.append((name,path))
        except OSError as error:
            report['not_run'].append({'case_id':name,'reason':str(error),'optional_OS_fixture':True})
    def execute(name,path):
        product=run([*([args.loader] if args.loader else []),args.artifact,'run','--compat=node',path],out,name+'-product')
        oracle=run([args.oracle,*FLAGS,path],out,name+'-oracle')
        passed=all(x['exit_code']==0 and not x['timed_out'] and x['stdout']['size_bytes']==x['stderr']['size_bytes']==0 for x in (product,oracle))
        report['cases'].append({'id':name,'fixture':identity(path),'product':product,'oracle':oracle,'status':'pass' if passed else 'fail'})
    try:
        os.symlink(target/'require.cjs',fixture/'canonical-require.xyz')
        os.symlink(target/'target.mjs',fixture/'canonical-known.xyz')
        os.symlink(target/'unknown.xyz',fixture/'canonical-unknown.mjs')
        cases.append(('canonical-target-extensions',fixture/'canonical-driver.mjs'))
        cases.append(('canonical-CJS-request-extension',fixture/'canonical-require.cjs'))
    except OSError as error:
        report['not_run'].append({'case_id':'canonical-target-extensions','reason':str(error),'optional_OS_fixture':True})
    for name,path in cases:execute(name,path)
    if os.name!='nt':
        (fixture/'package').mkdir()
        permission_sources={'blocked.mjs':'export const value=42;\n','package/package.json':'{"type":"module"}\n','package/entry.js':'export const value=43;\n',
            'permissions.mjs':"for(const [path,code] of [['./blocked.mjs','EACCES'],['./package/entry.js','ERR_INVALID_PACKAGE_CONFIG']]){let e;try{await import(path)}catch(error){e=error}if(!e||e.name!=='Error'||e.code!==code)throw Error('OS error classification');if(code==='EACCES'&&(e.errno!==-13||e.syscall!=='open'||!e.path.endsWith('/blocked.mjs')))throw Error('source OS fields');if(code==='ERR_INVALID_PACKAGE_CONFIG'&&(e.errno!==undefined||e.path!==undefined))throw Error('package OS fields');}\n"}
        for name,text in permission_sources.items():(fixture/name).write_text(text,encoding='utf-8',newline='\n')
        sources.update(permission_sources)
        # Retain input bytes before removing read permission. The normal user
        # performs both actual reads; no root permission simulation is used.
        for name in permission_sources:
            retained=out/'retained-fixtures'/name;retained.parent.mkdir(parents=True,exist_ok=True);retained.write_bytes((fixture/name).read_bytes())
        blocked=[fixture/'blocked.mjs',fixture/'package/package.json']
        for path in blocked:path.chmod(0)
        try:
            report['permission_context']={'uid':os.geteuid(),'modes':[{ 'path':str(p),'mode':oct(p.stat().st_mode&0o777)} for p in blocked]}
            execute('permissions',fixture/'permissions.mjs')
        finally:
            for path in blocked:path.chmod(0o600)
    else:
        (fixture/'acl-package').mkdir()
        permission_sources={
            'blocked.mjs': "globalThis.aclESM=true;export const value=42;\n",
            'blocked.cjs': "globalThis.aclCJS=true;module.exports=43;\n",
            'acl-package/package.json': '{"type":"module"}\n',
            'acl-package/entry.js': "globalThis.aclPackage=true;export const value=44;\n",
            'acl-esm.mjs': "let e;try{await import('./blocked.mjs')}catch(error){e=error}const path=decodeURIComponent(new URL('./blocked.mjs',import.meta.url).pathname).slice(1);if(!(e instanceof Error)||e.name!=='Error'||e.code!=='EPERM'||e.errno!==-4048||e.syscall!=='open'||e.path.replaceAll('\\\\','/')!==path||e.dest!==undefined||globalThis.aclESM!==undefined)throw Error('actual ACL ESM fields');\n",
            'acl-cjs.cjs': "let e;try{require('./blocked.cjs')}catch(error){e=error}if(!(e instanceof Error)||e.name!=='Error'||e.code!=='EPERM'||e.errno!==-4048||e.syscall!=='open'||e.path.replaceAll('\\\\','/')!==__dirname.replaceAll('\\\\','/')+'/blocked.cjs'||e.dest!==undefined||globalThis.aclCJS!==undefined)throw Error('actual ACL CJS fields');\n",
            'acl-package.mjs': "let e;try{await import('./acl-package/entry.js')}catch(error){e=error}if(!(e instanceof Error)||e.name!=='Error'||e.code!=='ERR_INVALID_PACKAGE_CONFIG'||e.errno!==undefined||e.syscall!==undefined||e.path!==undefined||e.dest!==undefined||globalThis.aclPackage!==undefined)throw Error('actual ACL package fields');\n",
            'acl-recovery.cjs': "if(require('./blocked.cjs')!==43||!globalThis.aclCJS)throw Error('actual ACL restored CJS read');\n",
            'acl-recovery.mjs': "if((await import('./blocked.mjs')).value!==42||(await import('./acl-package/entry.js')).value!==44||!globalThis.aclESM||!globalThis.aclPackage)throw Error('actual ACL restored reads');\n",
        }
        for name,text in permission_sources.items():(fixture/name).write_text(text,encoding='utf-8',newline='\n')
        sources.update(permission_sources)
        report['acl_commands']=[]
        def control(name,argv):
            result=run(argv,out,name)
            report['acl_commands'].append(result)
            if result['exit_code']!=0 or result['timed_out']:raise ValueError('Actual ACL fixture command failed: '+name)
            return result
        who=control('acl-user',['whoami','/user','/fo','csv','/nh'])
        sid=next(csv.reader(io.StringIO(Path(who['stdout']['path']).read_text())))[1]
        blocked=[fixture/name for name in ('blocked.mjs','blocked.cjs','acl-package/package.json')]
        report['permission_context']={'sid':sid,'denied_permission':'ReadData','actual_OS_fixture':True}
        try:
            for i,path in enumerate(blocked):control('acl-deny-'+str(i),['icacls',path,'/deny','*'+sid+':(RD)'])
            for name in ('esm','cjs','package'):execute('acl-'+name,fixture/('acl-'+name+('.cjs' if name=='cjs' else '.mjs')))
        finally:
            for i,path in enumerate(blocked):control('acl-restore-'+str(i),['icacls',path,'/remove:d','*'+sid])
            report['acl_restored']=all(path.read_bytes()==permission_sources[str(path.relative_to(fixture)).replace('\\','/')].encode() for path in blocked)
        execute('acl-recovery',fixture/'acl-recovery.mjs')
        execute('acl-recovery-cjs',fixture/'acl-recovery.cjs')

    for name in sources:
        original=fixture/name;retained=out/'retained-fixtures'/name;retained.parent.mkdir(parents=True,exist_ok=True);retained.write_bytes(original.read_bytes())
        if identity(original)['sha256']!=identity(retained)['sha256']:raise ValueError('Retained fixture differs')
        report['inputs'].append({'original':identity(original),'retained':identity(retained)})
    report['fixture_retained']=True
    report['status']='pass' if all(c['status']=='pass' for c in report['cases']) else 'fail'
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');print(report['status'])
    return 0 if report['status']=='pass' else 1


if __name__=='__main__':raise SystemExit(main())
