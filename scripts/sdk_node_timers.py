#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compile the public timer consumer outside the source from a sealed SDK."""
import os
import shutil
from build_ape import audit,identity,publish_ape,run
from input_lock import consumption_purpose
from sdk_link import link_portable
from sdk_node_format import regular_case
import ape_helpers

CASES={'unsafe-refresh':'host-unsafe-refresh.mjs','promise-listener':'host-promise-listener.mjs','warning-instances':'conversion.cjs','phase-small':'host-phases.mjs','phase-roomy':'host-phases.mjs','io-small':'host-io-phases.mjs','io-roomy':'host-io-phases.mjs','limits':None}

def compile_consumers(args,report,directory,tree,helpers,sdk,work,output):
    (work/'tmp').mkdir(parents=True)
    env=dict(os.environ,TMPDIR=str(work/'tmp'),SOURCE_DATE_EPOCH='0',LC_ALL='C',TZ='UTC',BUILDLOG=str(output/'qaplet-node-timers.build-commands.log'))
    report['node_timer_consumer']={'source':identity(sdk/'host-node-timers.c'),'archive':identity(sdk/'lib/libqaplet.a'),'include_directories':[str(sdk/'include')],'private_headers':False,'scope':'public unsafe retirement, Promise listener budget, persistent phases and actual logical stdout'}
    shutil.copytree(sdk/'node-timers',output/'node-timers')
    run(report,directory,'node-timers-compile',[tree/'bin/cosmocc','-Os','-D_GNU_SOURCE','-I'+str(sdk/'include'),'-c',sdk/'host-node-timers.c','-o',work/'host.o'],args.compile_timeout,work,env)
    name='qaplet-node-timers'
    link_portable(args,report,directory,tree,helpers,name,[work/'host.o',sdk/'lib/libqaplet.a'],work/(name+'.com'),work,env,libraries=('-lm','-lpthread'))
    publish_ape(work,output,name,helpers,ape_helpers.source_cache(args.helper_source_cache.resolve(),consumption_purpose('build',args.controlled_probe)))
    report['artifacts'].append(audit(args,report,directory,tree,name,output))

def run_supplied(args,report,directory,output,loader,fixtures):
    for mode,name in CASES.items():
        expected=('\x11'*65536 if mode.startswith('io-') else '')+'timer public C '+mode+': pass\n'
        command=[*loader,output/'qaplet-node-timers.com',mode]
        if name is not None:
            command.append(output/'node-timers'/name)
        regular_case(report,directory,'17-c-'+mode,command,expected,args.timeout)
