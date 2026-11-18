#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Sealed package-only public C process-view consumers and supplied CLI cases."""
import os,subprocess
from build_ape import audit,identity,publish_ape,run
from input_lock import consumption_purpose
from sdk_link import link_portable
from foundation import now
import ape_helpers

def compile_consumers(args,report,directory,tree,helpers,sdk,work,output):
    for name,source,wrapper in [('qaplet-node-process','host-node-process.c',''),('qaplet-node-process-fault','host-node-process.c','calloc'),('qaplet-process-warning-copy-retirement','node-warning-retirement.c','pthread_create'),('qaplet-node-process-ntstatus','host-node-process.c','GetProcAddress')]:
        controlled=wrapper=='calloc'
        here=work/name;(here/'tmp').mkdir(parents=True)
        env=dict(os.environ,TMPDIR=str(here/'tmp'),SOURCE_DATE_EPOCH='0',LC_ALL='C',TZ='UTC',BUILDLOG=str(output/(name+'.build-commands.log')))
        report.setdefault('process_view_consumers',[]).append({'source':identity(sdk/source),'archive':identity(sdk/'lib/libqaplet.a'),
            'include_directories':[str(sdk/'include')],'private_headers':False,'controlled_environment_allocation':controlled,'allocation_control_scope':'every calloc during the owner env admission/checkpoint window; no ordinal' if controlled else None,'controlled_helper_exit_fixture':wrapper=='pthread_create','controlled_native_status':wrapper=='GetProcAddress'})
        run(report,directory,name+'-compile',[tree/'bin/cosmocc','-Os','-D_GNU_SOURCE',*(['-DPROCESS_FAULT'] if controlled else ['-DPROCESS_NTSTATUS'] if wrapper=='GetProcAddress' else []),
            '-I'+str(sdk/'include'),'-c',sdk/source,'-o',here/'host.o'],args.compile_timeout,here,env)
        link_portable(args,report,directory,tree,helpers,name,[here/'host.o',sdk/'lib/libqaplet.a'],here/(name+'.com'),here,env,
            libraries=(*(['-Wl,--wrap='+wrapper] if wrapper else []),'-lm','-lpthread'))
        publish_ape(here,output,name,helpers,ape_helpers.source_cache(args.helper_source_cache.resolve(),consumption_purpose('build',args.controlled_probe)))
        report['artifacts'].append(audit(args,report,directory,tree,name,output))

def run_supplied(args,report,directory,output,loader,cli,modules):
    def execute(name,argv,expected=0,controlled=False,env=None):
        here=directory/name;here.mkdir();(here/'stdin.bin').write_bytes(b'');started=now();timed=False
        with (here/'stdin.bin').open('rb') as fi,(here/'stdout.log').open('wb') as fo,(here/'stderr.log').open('wb') as fe:
            try:code=subprocess.run(list(map(str,argv)),cwd=here,env=env,stdin=fi,stdout=fo,stderr=fe,timeout=args.timeout).returncode
            except subprocess.TimeoutExpired:code=None;timed=True
        out=(here/'stdout.log').read_bytes();err=(here/'stderr.log').read_bytes()
        command={'argv':list(map(str,argv)),'cwd':str(here),'exit_code':code,'timed_out':timed,'started_at':started,'finished_at':now(),
            'stdin':identity(here/'stdin.bin'),'stdout_log':str(here/'stdout.log'),'stderr_log':str(here/'stderr.log'),'stdio':'actual regular files','timeout_seconds':args.timeout}
        c_host=name.startswith('07-c-') or name=='07-controlled-warning-copy-retirement';stderr_ok=(err.count(b'MaxListenersExceededWarning')==1 and err.count(b'Error: qaplet07 printer reuse')==1) if name=='07-c-warning-copy-limit' else not err;passed=code==expected and not timed and stderr_ok and (out.endswith(b'quiescent destruction: pass\n') if c_host else not out)
        report['commands'].append(command);report['cases'].append({'case_id':name,'required':True,'status':'pass' if passed else 'fail','commands':[command],
            'controlled_environment_allocation':controlled,'allocation_control_scope':'every calloc during the owner env admission/checkpoint window; no ordinal' if controlled else None,'controlled_helper_exit_fixture':name=='07-controlled-warning-copy-retirement','controlled_native_status':name.startswith('07-c-ntstatus'),'native_status_scope':'ordinary stack-output provider error; no SDK allocator refusal' if name.startswith('07-c-ntstatus') else None,'controlled_notify_reentry':name=='07-c-notify','platform_scope':report['host']['os'],'fixture':identity(next((value for value in argv if str(value).endswith('.mjs')),argv[-1])),
            'actual':{'exit_code':code,'stdout':out.decode('utf-8',errors='replace'),'stderr':err.decode('utf-8',errors='replace')},
            'native_cleanup_complete':passed if c_host else None})
    for mode,fixture,controlled in [('tmpdir-default','tmpdir-budget',False),('tmpdir-lower','tmpdir-budget',False),('stop-coercion','stop-coercion',False),('warning-copy-limit','warning-copy-limit',False),('notify','notify',False),('default-budgets','default-budgets',False),('snapshot','snapshot',False),('listener-one','listener-one',False),('warning-ignore','warning-ignore',False),('isolation','isolation',False),('limits','env-limits',False),('native','native-limit',False),('safe-error','safe-error',False),
                                    ('fault','env-fault',True),('stop-first','env-fault',True)]:
        execute('07-c-'+mode,[*loader,output/('qaplet-node-process-fault.com' if controlled else 'qaplet-node-process.com'),'--'+mode,
            modules/('node-process-'+fixture+'.mjs'),*([loader[0]] if mode=='snapshot' and loader else [])],controlled=controlled)
    execute('07-controlled-warning-copy-retirement',[*loader,output/'qaplet-process-warning-copy-retirement.com',modules/'node-process-warning-print-order.mjs','--queued-copy'])
    for case in ('identity','shape','env','env-case','env-order','env-replacement','cwd-os-limit','home-empty','empty-env','facade'):
        execute('07-cli-'+case,[*loader,cli,'run','--compat=node',modules/('node-process-'+case+'.mjs')])
    for case in ('tmpdir','tmpdir-budget'):
        execute('07-cli-'+case,[*loader,cli,'run','--compat=node',modules/('node-os-'+case+'.mjs')])
    execute('07-cli-argv',[*loader,cli,'run','--compat=node',modules/'node-process-argv.mjs','--',
        'arg one','C:\\qaplet07\\literal path','quote"double','trailing\\','ü😀'])
    if report['host']['os']=='Windows':
        for mode,fixture in [('ntstatus','os-native-error'),('ntstatus-memory','os-native-memory')]:
            execute('07-c-'+mode,[output/'qaplet-node-process-ntstatus.com','--'+mode,modules/('node-process-'+fixture+'.mjs')])
        env=dict(os.environ,QAPLET_07_RAW_PATH='C:\\qaplet-07\\raw path')
        execute('07-cli-env-raw',[*loader,cli,'run','--compat=node',modules/'node-process-env-raw.mjs'],env=env)
