#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compile a package-only Buffer consumer on Ubuntu and run supplied bytes."""
import os
import shutil
from build_ape import audit,identity,publish_ape,run
from input_lock import consumption_purpose
from sdk_link import link_portable
import ape_helpers

def compile_consumers(args,report,directory,tree,helpers,sdk,work,output):
    work.mkdir(parents=True);(work/'tmp').mkdir()
    env=dict(os.environ,TMPDIR=str(work/'tmp'),SOURCE_DATE_EPOCH='0',LC_ALL='C',TZ='UTC',
             BUILDLOG=str(output/'qaplet-node-buffer.build-commands.log'))
    report['node_buffer_consumer']={'source':identity(sdk/'host-node-buffer.c'),
        'archive':identity(sdk/'lib/libqaplet.a'),'include_directories':[str(sdk/'include')],'private_headers':False}
    run(report,directory,'buffer-compile',[tree/'bin/cosmocc','-Os','-D_GNU_SOURCE',
        '-I'+str(sdk/'include'),'-c',sdk/'host-node-buffer.c','-o',work/'host.o'],args.compile_timeout,work,env)
    name='qaplet-node-buffer'
    link_portable(args,report,directory,tree,helpers,name,[work/'host.o',sdk/'lib/libqaplet.a'],
        work/(name+'.com'),work,env)
    publish_ape(work,output,name,helpers,ape_helpers.source_cache(args.helper_source_cache.resolve(),
        consumption_purpose('build',args.controlled_probe)))
    report['artifacts'].append(audit(args,report,directory,tree,name,output))
    shutil.copytree(sdk/'node-buffer',output/'node-buffer')
    report['node_buffer_fixtures']=[identity(p) for p in sorted((output/'node-buffer').rglob('*')) if p.is_file()]

def run_supplied(args,report,directory,output,loader):
    command,stdout,stderr=run(report,directory,'09-buffer-public-c',
        [*loader,output/'qaplet-node-buffer.com',output/'node-buffer/backing.mjs'],args.timeout,expected=None)
    passed=command['exit_code']==0 and not command['timed_out'] and stdout.endswith('retirement: pass\n') and not stderr
    report['cases'].append({'case_id':'09-buffer-public-c','required':True,
        'status':'pass' if passed else 'fail','commands':[command],
        'artifact':identity(output/'qaplet-node-buffer.com'),
        'actual':{'stdout':stdout,'stderr':stderr,'exit_code':command['exit_code']},
        'platform_scope':report['host']['os'],'native_cleanup_complete':passed})
    fixture=output/'node-buffer/stream-aliases.mjs'
    for case_id,mode in (('39-buffer-stream-aliases','--stream-aliases'),('39-buffer-owning-heap','--heap-queue')):
        command,stdout,stderr=run(report,directory,case_id,
            [*loader,output/'qaplet-node-buffer.com',mode,fixture],args.timeout,expected=None)
        passed=command['exit_code']==0 and not command['timed_out'] and stdout.count('Buffer and Stream sample ')==9 and not stderr
        report['cases'].append({'case_id':case_id,'required':True,
            'status':'pass' if passed else 'fail','commands':[command],
            'artifact':identity(output/'qaplet-node-buffer.com'),
            'actual':{'stdout':stdout,'stderr':stderr,'exit_code':command['exit_code']},
            'platform_scope':report['host']['os'],'native_cleanup_complete':passed})
