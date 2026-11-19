#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build and consume sealed public C termination cases; no engine headers."""
import json
import os
import signal
import subprocess
from build_ape import audit, identity, publish_ape, run
from foundation import now
from input_lock import consumption_purpose
from sdk_link import link_portable
import ape_helpers

MODES=('sync','signed','async','executor','then','await','async-generator','generator-await','esm','tla','dynamic','event','warning','timer','abort','tick','microtask','pending-tick','pending-microtask','held','stop','stop-thread','host-deadline','heap','close')

def compile_consumers(args,report,directory,tree,helpers,sdk,work,output):
    for name,fault in (('qaplet-node-exit',False),('qaplet-node-exit-allocation',True)):
        here=work/name;(here/'tmp').mkdir(parents=True)
        env=dict(os.environ,TMPDIR=str(here/'tmp'),SOURCE_DATE_EPOCH='0',LC_ALL='C',TZ='UTC',BUILDLOG=str(output/(name+'.build-commands.log')))
        report.setdefault('node_exit_consumers',[]).append({'source':identity(sdk/'host-node-exit.c'),'header':identity(sdk/'include/qaplet.h'),
            'archive':identity(sdk/'lib/libqaplet.a'),'private_headers':False,'controlled_allocator_fixture':fault})
        run(report,directory,name+'-compile',[tree/'bin/cosmocc','-Os','-D_GNU_SOURCE',*(['-DQAPLET_EXIT_ALLOCATOR_PROBE'] if fault else []),
            '-I'+str(sdk/'include'),'-c',sdk/'host-node-exit.c','-o',here/'host.o'],args.compile_timeout,here,env)
        link_portable(args,report,directory,tree,helpers,name,[here/'host.o',sdk/'lib/libqaplet.a'],here/(name+'.com'),here,env,
            libraries=(*(['-Wl,--wrap=malloc'] if fault else []),'-lm','-lpthread'))
        publish_ape(here,output,name,helpers,ape_helpers.source_cache(args.helper_source_cache.resolve(),consumption_purpose('build',args.controlled_probe)))
        report['artifacts'].append(audit(args,report,directory,tree,name,output))

def run_supplied(args,report,directory,output,loader):
    for mode in (*MODES,'allocation'):
        here=directory/('19-c-'+mode);here.mkdir();fixture=here/'fixture';fixture.mkdir();(here/'stdin.bin').write_bytes(b'')
        binary=output/('qaplet-node-exit-allocation.com' if mode=='allocation' else 'qaplet-node-exit.com')
        argv=list(map(str,[*loader,binary,mode,fixture]));started=now();timed_out=False
        with (here/'stdin.bin').open('rb') as stdin,(here/'stdout.log').open('wb') as stdout,(here/'stderr.log').open('wb') as stderr:
            options={'creationflags':subprocess.CREATE_NEW_PROCESS_GROUP} if os.name=='nt' else {'start_new_session':True}
            with subprocess.Popen(argv,stdin=stdin,stdout=stdout,stderr=stderr,cwd=here,**options) as p:
                try:p.wait(timeout=args.timeout)
                except subprocess.TimeoutExpired:
                    timed_out=True
                    if os.name=='nt':
                        subprocess.run([os.path.join(os.environ['SystemRoot'],'System32','taskkill.exe'),'/PID',str(p.pid),'/T','/F'],capture_output=True,timeout=5)
                        if p.poll() is None:p.kill()
                    else:os.killpg(p.pid,signal.SIGKILL)
                    p.wait(timeout=5)
        command={'argv':argv,'cwd':str(here),'exit_code':p.returncode,'timed_out':timed_out,'timeout_seconds':args.timeout,
            'started_at':started,'finished_at':now(),'stdin':identity(here/'stdin.bin'),'stdout_log':str(here/'stdout.log'),'stderr_log':str(here/'stderr.log'),
            'stdio':'actual regular files','wait_reaped':True}
        report['commands'].append(command);stdout=(here/'stdout.log').read_text(encoding='utf-8');stderr=(here/'stderr.log').read_text(encoding='utf-8')
        actual=json.loads(stdout) if p.returncode==0 and not timed_out and stdout else None
        passed=p.returncode==0 and not timed_out and not stderr and actual is not None
        report['cases'].append({'case_id':'19-c-'+mode,'required':True,'status':'pass' if passed else 'fail','commands':[command],
            'artifact':identity(binary),'fixture_sources':[identity(p) for p in sorted(fixture.rglob('*')) if p.is_file()],'actual':actual,'controlled_allocator_fixture':mode=='allocation','controlled_engine_quota_fixture':mode=='heap','controlled_external_stop_fixture':mode=='stop-thread','real_host_deadline_wait_fixture':mode=='host-deadline',
            'native_cleanup_complete':passed,'scope':'Public C snapshots observe retained pure-JS storage; held executor requires actual release and native join before destroy'})
