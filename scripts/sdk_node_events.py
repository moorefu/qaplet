#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Outside-source sealed SDK EventEmitter consumers and supplied-byte cases."""
import os,subprocess
from pathlib import Path
from build_ape import audit,identity,publish_ape,run
from input_lock import consumption_purpose
from sdk_link import link_portable
from foundation import now
import ape_helpers

def compile_consumers(args,report,directory,tree,helpers,sdk,work,output):
    for name,source,wrapped in [('qaplet-node-events','host-node-events.c',False),
                                ('qaplet-warning-retirement','node-warning-retirement.c',True)]:
        here=work/name;(here/'tmp').mkdir(parents=True)
        env=dict(os.environ,TMPDIR=str(here/'tmp'),SOURCE_DATE_EPOCH='0',LC_ALL='C',TZ='UTC',
                 BUILDLOG=str(output/(name+'.build-commands.log')))
        report.setdefault('event_consumers',[]).append({'source':identity(sdk/source),'archive':identity(sdk/'lib/libqaplet.a'),
            'include_directories':[str(sdk/'include')],'private_headers':False,'controlled_helper_exit_fixture':wrapped})
        run(report,directory,name+'-compile',[tree/'bin/cosmocc','-Os','-D_GNU_SOURCE','-I'+str(sdk/'include'),
            '-c',sdk/source,'-o',here/'host.o'],args.compile_timeout,here,env)
        link_portable(args,report,directory,tree,helpers,name,[here/'host.o',sdk/'lib/libqaplet.a'],here/(name+'.com'),here,env,
            libraries=(*(['-Wl,--wrap=pthread_create'] if wrapped else []),'-lm','-lpthread'))
        publish_ape(here,output,name,helpers,ape_helpers.source_cache(args.helper_source_cache.resolve(),consumption_purpose('build',args.controlled_probe)))
        report['artifacts'].append(audit(args,report,directory,tree,name,output))

def run_supplied(args,report,directory,output,loader,cli,modules):
    def execute(name,argv,expected=0,check=None,controlled=False):
        here=directory/name;here.mkdir();(here/'stdin.bin').write_bytes(b'')
        started=now();timed=False
        with (here/'stdin.bin').open('rb') as fi,(here/'stdout.log').open('wb') as fo,(here/'stderr.log').open('wb') as fe:
            try:result=subprocess.run(list(map(str,argv)),cwd=here,stdin=fi,stdout=fo,stderr=fe,timeout=args.timeout);code=result.returncode
            except subprocess.TimeoutExpired:timed=True;code=None
        stdout=(here/'stdout.log').read_bytes();stderr=(here/'stderr.log').read_bytes()
        command={'argv':list(map(str,argv)),'cwd':str(here),'exit_code':code,'timed_out':timed,'started_at':started,'finished_at':now(),
                 'stdout_log':str(here/'stdout.log'),'stderr_log':str(here/'stderr.log'),'timeout_seconds':args.timeout}
        passed=code==expected and not timed and (bool(check(stdout,stderr)) if check else not stdout and not stderr)
        report['commands'].append(command)
        report['cases'].append({'case_id':name,'required':True,'status':'pass' if passed else 'fail','commands':[command],
            'controlled_helper_exit_fixture':controlled,'platform_scope':report['host']['os'],
            'actual':{'exit_code':code,'stdout':stdout.decode('utf-8',errors='replace'),'stderr':stderr.decode('utf-8',errors='replace')},
            'expected':{'exit_code':expected},'native_cleanup_complete':passed if name.startswith('05-c-') or controlled else None})
    c_cases=[('limits','limits'),('default','default-limits'),('stop','stop'),('failed','failed'),('gc','gc'),('remove-all','remove-all-accounting'),
             ('warning-native','warning-native'),('warning-data','warning-data'),('warning-operation','warning-room'),('warning-busy','warning-busy')]
    if report['host']['os']=='Windows':c_cases.append(('warning-handles','warning-room'))
    for mode,file in c_cases:
        execute('05-c-'+mode,[*loader,output/'qaplet-node-events.com','--'+mode,modules/('node-events-'+file+'.mjs')],
            check=lambda out,err,mode=mode:out.endswith(b'quiescent destruction: pass\n') and
                (b'MaxListenersExceededWarning' in err and b'node events line' not in err if mode in ('warning-native','warning-data','warning-busy') else not err))
        report['cases'][-1]['controlled_engine_fixture']=mode in ('failed','gc')
    execute('05-controlled-warning-retirement',[*loader,output/'qaplet-warning-retirement.com',modules/'node-events-warning.mjs'],
        controlled=True,check=lambda out,err:out.startswith(b'controlled warning helper exit:') and out.endswith(b'pass\n') and err.count(b'MaxListenersExceededWarning')==1)
    for case in ('order','removal','remove-all-reentry','remove-all-three','once','once-notifications','meta','error','max','intrinsics','construction','shape'):
        execute('05-cli-'+case,[*loader,cli,'run','--compat=node',modules/('node-events-'+case+'.mjs')])
    for case in ('cjs-first','esm-first'):
        execute('05-cli-'+case,[*loader,cli,'run','--compat=node',modules/('node-events-'+case+'.cjs')])
    execute('05-cli-warning',[*loader,cli,'run','--compat=node',modules/'node-events-warning.mjs'],
        check=lambda out,err:not out and err.count(b'MaxListenersExceededWarning')==1)
    execute('05-cli-missing-export',[*loader,cli,'run','--compat=node',modules/'node-events-missing.mjs'],1,
        check=lambda out,err:not out and bool(err))
    execute('05-legacy-isolation',[*loader,cli,'run',modules/'node-events-order.mjs'],1,check=lambda out,err:not out and bool(err))
