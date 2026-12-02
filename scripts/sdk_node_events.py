#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Outside-source sealed SDK EventEmitter consumers and supplied-byte cases."""
import os,subprocess
from build_ape import BuildError,audit,identity,publish_ape,run
from input_lock import consumption_purpose
from sdk_link import link_portable
from foundation import now
import ape_helpers

LISTENER_HOST = 'qaplet-node-events'
GC_HOST = 'qaplet-node-events-gc'
GC_SOURCE = 'host-node-events-gc.c'
GC_WRAPS = ('JS_NewRuntime2', 'JS_FreeRuntime')
GC_FLAGS = ('-DEVENT_GC_PROBE',)
GC_SCOPE = 'controlled-engine-gc'
GC_MARKER = b'EventEmitter controlled engine GC: reachable cycles, recovered listener quota, quiescent destruction: pass\n'


def compile_consumers(args,report,directory,tree,helpers,sdk,work,output):
    for name,source,wraps in [(LISTENER_HOST,'host-node-events.c',()),
                              (GC_HOST,'host-node-events.c',GC_WRAPS),
                              ('qaplet-warning-retirement','node-warning-retirement.c',('pthread_create',))]:
        gc = name == GC_HOST
        here=work/name;(here/'tmp').mkdir(parents=True)
        env=dict(os.environ,TMPDIR=str(here/'tmp'),SOURCE_DATE_EPOCH='0',LC_ALL='C',TZ='UTC',
                 BUILDLOG=str(output/(name+'.build-commands.log')))
        report.setdefault('event_consumers',[]).append({'source':identity(sdk/source),'archive':identity(sdk/'lib/libqaplet.a'),
            'include_directories':[str(sdk/'include')],'private_headers':False,
            'controlled_helper_exit_fixture':'pthread_create' in wraps,'controlled_engine_gc':gc})
        flags = ['-Os','-D_GNU_SOURCE',*(GC_FLAGS if gc else ()), '-I'+str(sdk/'include')]
        objects = [here/'host.o']
        run(report,directory,name+'-compile',[tree/'bin/cosmocc',*flags,
            '-c',sdk/source,'-o',objects[0]],args.compile_timeout,here,env)
        if gc:
            objects.append(here/'gc.o')
            run(report,directory,name+'-compile-collector',[tree/'bin/cosmocc',*flags,
                '-c',sdk/GC_SOURCE,'-o',objects[-1]],args.compile_timeout,here,env)
            report['event_consumers'][-1]['collector'] = identity(sdk/GC_SOURCE)
        link_portable(args,report,directory,tree,helpers,name,[*objects,sdk/'lib/libqaplet.a'],here/(name+'.com'),here,env,
            libraries=(*('-Wl,--wrap='+symbol for symbol in wraps),'-lm','-lpthread'))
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
    gc_image = output/(GC_HOST+'.com')
    gc_artifact = identity(gc_image)
    audits = [item for item in report['artifacts'] if item['name'] == GC_HOST]
    if (len(audits) != 1 or audits[0]['audit']['status'] != 'pass'
            or any(audits[0][key] != value for key, value in gc_artifact.items())):
        raise BuildError('A matching audited EventEmitter GC Host is required')
    c_cases=[('limits','limits'),('default','default-limits'),('stop','stop'),('failed','failed'),('remove-all','remove-all-accounting'),
             ('warning-native','warning-native'),('warning-data','warning-data'),('warning-operation','warning-room'),('warning-busy','warning-busy')]
    if report['host']['os']=='Windows':c_cases.append(('warning-handles','warning-room'))
    for mode,file in c_cases:
        execute('05-c-'+mode,[*loader,output/(LISTENER_HOST+'.com'),'--'+mode,modules/('node-events-'+file+'.mjs')],
            check=lambda out,err,mode=mode:out.endswith(b'quiescent destruction: pass\n') and
                (b'MaxListenersExceededWarning' in err and b'node events line' not in err if mode in ('warning-native','warning-data','warning-busy') else not err))
        report['cases'][-1]['controlled_engine_fixture']=mode == 'failed'
    execute('05-c-gc',[*loader,gc_image,'--gc',modules/'node-events-gc.mjs'],
            check=lambda out,err:out == GC_MARKER and not err)
    report['cases'][-1].update(artifact=gc_artifact, scope=GC_SCOPE, controlled_engine_fixture=True)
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
