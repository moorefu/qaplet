#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Sealed-package public Node resource consumer, compiled outside the source."""
import os
from build_ape import audit, identity, publish_ape, run
from input_lock import consumption_purpose
from sdk_link import link_portable
import ape_helpers

def compile_consumers(args,report,directory,tree,helpers,sdk,work,output):
    work.mkdir(parents=True)
    (work/'tmp').mkdir()
    env=dict(os.environ,TMPDIR=str(work/'tmp'),SOURCE_DATE_EPOCH='0',LC_ALL='C',TZ='UTC',
             BUILDLOG=str(output/'qaplet-node-resources.build-commands.log'))
    report['node_resource_consumer']={'source':identity(sdk/'host-node-resources.c'),
        'archive':identity(sdk/'lib/libqaplet.a'),'include_directories':[str(sdk/'include')],'private_headers':False}
    run(report,directory,'node-resources-compile',[tree/'bin/cosmocc','-Os','-D_GNU_SOURCE',
        '-I'+str(sdk/'include'),'-c',sdk/'host-node-resources.c','-o',work/'host.o'],args.compile_timeout,work,env)
    name='qaplet-node-resources'
    link_portable(args,report,directory,tree,helpers,name,[work/'host.o',sdk/'lib/libqaplet.a'],
        work/(name+'.com'),work,env)
    publish_ape(work,output,name,helpers,ape_helpers.source_cache(args.helper_source_cache.resolve(),
        consumption_purpose('build',args.controlled_probe)))
    report['artifacts'].append(audit(args,report,directory,tree,name,output))

def run_supplied(args,report,directory,output,loader):
    artifact=output/'qaplet-node-resources.com'
    command,stdout,stderr=run(report,directory,'05-node-resource-public-c',[*loader,artifact],args.timeout,expected=None)
    passed=command['exit_code']==0 and not command['timed_out'] and stdout.endswith('retired cleanly: pass\n') and not stderr
    report['cases'].append({'case_id':'05-node-resource-public-c','required':True,
        'status':'pass' if passed else 'fail','commands':[command],'artifact':identity(artifact),
        'actual':{'stdout':stdout,'stderr':stderr,'exit_code':command['exit_code']},
        'platform_scope':report['host']['os'],'native_cleanup_complete':passed})
