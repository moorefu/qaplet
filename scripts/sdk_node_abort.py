#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Sealed-package, outside-source public Abort/EventTarget C application."""
import os
import shutil
from build_ape import audit, identity, publish_ape, run
from input_lock import consumption_purpose
from sdk_link import link_portable
import ape_helpers


def compile_consumers(args, report, directory, tree, helpers, sdk, work, output):
    work.mkdir(parents=True);(work/'tmp').mkdir()
    env=dict(os.environ,TMPDIR=str(work/'tmp'),SOURCE_DATE_EPOCH='0',LC_ALL='C',TZ='UTC',BUILDLOG=str(output/'qaplet-node-abort.build-commands.log'))
    report['node_abort_consumer']={'source':identity(sdk/'host-node-abort.c'),'archive':identity(sdk/'lib/libqaplet.a'),
        'include_directories':[str(sdk/'include')],'private_headers':False}
    shutil.copytree(sdk/'node-abort',output/'node-abort')
    run(report,directory,'node-abort-compile',[tree/'bin/cosmocc','-Os','-D_GNU_SOURCE','-I'+str(sdk/'include'),'-c',sdk/'host-node-abort.c','-o',work/'host.o'],args.compile_timeout,work,env)
    name='qaplet-node-abort'
    link_portable(args,report,directory,tree,helpers,name,[work/'host.o',sdk/'lib/libqaplet.a'],work/(name+'.com'),work,env)
    publish_ape(work,output,name,helpers,ape_helpers.source_cache(args.helper_source_cache.resolve(),consumption_purpose('build',args.controlled_probe)))
    report['artifacts'].append(audit(args,report,directory,tree,name,output))
    report['node_abort_engine_probe']={'source':identity(sdk/'host-node-abort-gc.c'),'controlled_engine_probe':True,
        'scope':'engine GC before public engine jobs; no private Qaplet fields, allocation-count checks or ordinary OS claim'}
    run(report,directory,'node-abort-gc-compile',[tree/'bin/cosmocc','-Os','-D_GNU_SOURCE','-c',sdk/'host-node-abort-gc.c','-o',work/'gc.o'],args.compile_timeout,work,env)
    name='qaplet-node-abort-gc'
    link_portable(args,report,directory,tree,helpers,name,[work/'host.o',work/'gc.o',sdk/'lib/libqaplet.a'],work/(name+'.com'),work,env,libraries=('-Wl,--wrap=JS_ExecutePendingJob','-lm','-lpthread'))
    publish_ape(work,output,name,helpers,ape_helpers.source_cache(args.helper_source_cache.resolve(),consumption_purpose('build',args.controlled_probe)))
    report['artifacts'].append(audit(args,report,directory,tree,name,output))



def run_supplied(args, report, directory, output, loader):
    artifact=output/'qaplet-node-abort.com'
    for case,fixture,mode in [('06-event-target-public-budget','listener-budget.mjs',[]),('06-timeout-public-owner','timeout-host.mjs',['timeout']),('06-signal-public-budget','signal-budget.mjs',['signal']),('06-shared-ee-et-budget','mixed-listener-budget.mjs',['mixed']),('06-stop-no-listeners','stop-host.mjs',['stop']),('06-close-pending','close-host.mjs',['close']),('06-real-engine-memory-first-cause','failed-host.mjs',['failed']),('06-default-hard-cap-isolation','default-isolation.mjs',['defaults']),('06-listener-exception-channel','listener-error-host.mjs',['exception'])]:
        command,stdout,stderr=run(report,directory,case,[*loader,artifact,output/'node-abort'/fixture,*mode],args.timeout,expected=None)
        passed=command['exit_code']==0 and not command['timed_out'] and stdout.endswith('owner delivery and retired cleanup: pass\n') and not stderr
        report['cases'].append({'case_id':case,'required':True,'status':'pass' if passed else 'fail','commands':[command],
            'artifact':identity(artifact),'actual':{'stdout':stdout,'stderr':stderr,'exit_code':command['exit_code']},'platform_scope':report['host']['os'],'native_cleanup_complete':passed})

    artifact=output/'qaplet-node-abort-gc.com'
    for case,fixture in [('06-controlled-engine-retention','retention-probe.mjs'),
                         ('06-independent-timeout-retention','composite-timeout-retention.mjs'),
                         ('06-shared-timeout-observer','shared-timeout-observer.mjs'),
                         ('06-observer-diamond-timeout','observer-diamond-timeout.mjs'),
                         ('06-observer-removal-recovery','observer-removal-recovery.mjs')]:
        command,stdout,stderr=run(report,directory,case,[*loader,artifact,output/'node-abort'/fixture,'retention'],args.timeout,expected=None)
        passed=command['exit_code']==0 and not command['timed_out'] and stdout.endswith('owner delivery and retired cleanup: pass\n') and not stderr
        report['cases'].append({'case_id':case,'required':True,'status':'pass' if passed else 'fail','commands':[command],
            'artifact':identity(artifact),'actual':{'stdout':stdout,'stderr':stderr,'exit_code':command['exit_code']},'scope':'controlled-engine-gc',
            'controlled_engine_probe':True,'platform_scope':report['host']['os'],'native_cleanup_complete':passed})
