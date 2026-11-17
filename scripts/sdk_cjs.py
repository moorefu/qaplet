#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""CJS public C consumers built from the sealed SDK outside the source tree."""
import os
from pathlib import Path
import signal
import subprocess
from foundation import now
from build_ape import audit, identity, publish_ape, run
from input_lock import consumption_purpose
from sdk_link import link_portable
import ape_helpers


def compile_consumers(args, report, directory, tree, helpers, sdk, work, output):
    for name, source, wrapped in (('qaplet-cjs-host', 'host-m3-cjs.c', ()),
                                   ('qaplet-cjs-faults', 'm3-cjs-faults.c', ('calloc','realpath')),
                                   ('qaplet-cjs-close-faults', 'm3-cjs-close-faults.c', ('fclose',))):
        here=work/name
        (here/'tmp').mkdir(parents=True)
        env=dict(os.environ,TMPDIR=str(here/'tmp'),SOURCE_DATE_EPOCH='0',LC_ALL='C',TZ='UTC',
                 BUILDLOG=str(output/(name+'.build-commands.log')))
        report.setdefault('cjs_consumers',[]).append({'source':identity(sdk/source),'archive':identity(sdk/'lib/libqaplet.a'),
            'include_directories':[str(sdk/'include')],'private_headers':False,'wrapped_symbols':list(wrapped),
            'controlled_allocator_fixture':'calloc' in wrapped,'controlled_close_failure_fixture':'fclose' in wrapped})
        run(report,directory,name+'-compile',[tree/'bin/cosmocc','-Os','-D_GNU_SOURCE','-DSDK_STANDALONE',
            '-I'+str(sdk/'include'),'-c',sdk/source,'-o',here/'host.o'],args.compile_timeout,here,env)
        link_portable(args,report,directory,tree,helpers,name,[here/'host.o',sdk/'lib/libqaplet.a'],
            here/(name+'.com'),here,env,libraries=(*('-Wl,--wrap='+s for s in wrapped),'-lm','-lpthread'))
        publish_ape(here,output,name,helpers,ape_helpers.source_cache(args.helper_source_cache.resolve(),
            consumption_purpose('build',args.controlled_probe)))
        report['artifacts'].append(audit(args,report,directory,tree,name,output))


def run_supplied(args, report, directory, output, loader, modules):
    for case,name,fixture,text,controlled in (
        ('11-package-c','qaplet-cjs-host','cjs-entry.cjs','M3 CJS: wrapper, real repair/retry, cache ownership, finite limits, stop/deadline and close: pass\n',False),
        ('11-core-first-cause','qaplet-cjs-faults','cjs-allocation-fault.cjs','M3 CJS controlled allocation: caught reload cannot clear core first cause; close and fresh Runtime: pass\n',True),
    ):
        artifact=output/(name+'.com')
        command,stdout,stderr=run(report,directory,case,[*loader,artifact,modules/fixture],args.timeout,expected=None)
        passed=command['exit_code']==0 and not command['timed_out'] and stdout==text and not stderr
        report['cases'].append({'case_id':case,'required':True,'status':'pass' if passed else 'fail',
            'controlled_allocator_fixture':controlled,'commands':[command],'artifact':identity(artifact),
            'fixture':identity(modules/fixture),'actual':{'stdout':stdout,'stderr':stderr,'exit_code':command['exit_code']},
            'platform_scope':report['host']['os'],'native_cleanup_complete':passed})
    case='11-realpath-first-cause';artifact=output/'qaplet-cjs-faults.com';fixture=modules/'cjs-allocation-fault.cjs'
    command,stdout,stderr=run(report,directory,case,[*loader,artifact,fixture,'realpath'],args.timeout,expected=None)
    passed=command['exit_code']==0 and not command['timed_out'] and stdout=='M3 CJS controlled realpath ENOMEM: caught first resolution preserves memory first cause: pass\n' and not stderr
    report['cases'].append({'case_id':case,'required':True,'status':'pass' if passed else 'fail',
        'controlled_named_failure':'realpath(cjs-cache-child.cjs): ENOMEM','commands':[command],
        'artifact':identity(artifact),'fixture':identity(fixture),'actual':{'stdout':stdout,'stderr':stderr,'exit_code':command['exit_code']},
        'platform_scope':report['host']['os'],'native_cleanup_complete':passed})
    # Actual regular-file standard input makes the shared stdio admission
    # observable on both hosts, independently of unsupported Windows pipes.
    case='11-close-uncertain-quota';artifact=output/'qaplet-cjs-close-faults.com';fixture=modules/'cjs-close-fault.cjs'
    cwd=directory/(case+'-cwd');capture=directory/(case+'-capture');cwd.mkdir();capture.mkdir()
    (capture/'stdin.bin').write_bytes(b'')
    argv=[str(p) for p in [*loader,artifact,fixture]];started=now();timed_out=False
    with (capture/'stdin.bin').open('rb') as fi,(capture/'stdout.log').open('wb') as fo,(capture/'stderr.log').open('wb') as fe:
        options={'creationflags':subprocess.CREATE_NEW_PROCESS_GROUP} if os.name=='nt' else {'start_new_session':True}
        with subprocess.Popen(argv,cwd=cwd,stdin=fi,stdout=fo,stderr=fe,**options) as proc:
            try:proc.wait(timeout=args.timeout)
            except subprocess.TimeoutExpired:
                timed_out=True
                if os.name=='nt':
                    subprocess.run([str(Path(os.environ['SystemRoot'])/'System32/taskkill.exe'),'/PID',str(proc.pid),'/T','/F'],capture_output=True,timeout=5)
                    if proc.poll() is None:proc.kill()
                else:os.killpg(proc.pid,signal.SIGKILL)
                proc.wait(timeout=5)
    stdout=(capture/'stdout.log').read_text(encoding='utf-8');stderr=(capture/'stderr.log').read_text(encoding='utf-8')
    expected='M3 CJS controlled close: uncertain source/stdio/process quota charged; CLOSED ownership retained and destroy BUSY: pass\n'
    passed=proc.returncode==0 and not timed_out and stdout==expected and not stderr
    command={'argv':argv,'cwd':str(cwd),'exit_code':proc.returncode,'timed_out':timed_out,'timeout_seconds':args.timeout,
        'started_at':started,'finished_at':now(),'stdin':identity(capture/'stdin.bin'),
        'stdout_log':str(capture/'stdout.log'),'stderr_log':str(capture/'stderr.log'),'stdio':'actual regular files'}
    report['commands'].append(command)
    report['cases'].append({'case_id':case,'required':True,'status':'pass' if passed else 'fail',
        'controlled_close_failure_fixture':True,'commands':[command],'artifact':identity(artifact),'fixture':identity(fixture),
        'actual':{'stdout':stdout,'stderr':stderr,'exit_code':proc.returncode},'platform_scope':report['host']['os'],
        'native_cleanup_complete':False,'unknown_ownership_retained':passed,'destroy_busy_expected':True})
