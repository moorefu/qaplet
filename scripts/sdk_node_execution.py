#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build and run the sealed-package public execution configuration consumer."""
import os
from build_ape import audit,identity,publish_ape,run
from input_lock import consumption_purpose
from sdk_link import link_portable
from sdk_node_format import regular_case
import ape_helpers

def compile_consumers(args,report,directory,tree,helpers,sdk,work,output):
 name='qaplet-node-execution-config';here=work/name;(here/'tmp').mkdir(parents=True)
 environment=dict(os.environ,TMPDIR=str(here/'tmp'),SOURCE_DATE_EPOCH='0',LC_ALL='C',TZ='UTC',BUILDLOG=str(output/(name+'.build-commands.log')))
 report['node_execution_consumer']={'source':identity(sdk/'host-node-execution-config.c'),'header':identity(sdk/'include/qaplet.h'),'archive':identity(sdk/'lib/libqaplet.a'),'private_headers':False}
 run(report,directory,name+'-compile',[tree/'bin/cosmocc','-Os','-D_GNU_SOURCE','-I'+str(sdk/'include'),'-c',sdk/'host-node-execution-config.c','-o',here/'host.o'],args.compile_timeout,here,environment)
 link_portable(args,report,directory,tree,helpers,name,[here/'host.o',sdk/'lib/libqaplet.a'],here/(name+'.com'),here,environment,libraries=('-lm','-lpthread'))
 publish_ape(here,output,name,helpers,ape_helpers.source_cache(args.helper_source_cache.resolve(),consumption_purpose('build',args.controlled_probe)))
 report['artifacts'].append(audit(args,report,directory,tree,name,output))

def run_supplied(args,report,directory,output,loader):
 regular_case(report,directory,'18-c-execution-config',[*loader,output/'qaplet-node-execution-config.com'],'execution config public C: pass\n',args.timeout)
