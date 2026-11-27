#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compile and execute sealed public-C package resolver consumers."""
import os
from pathlib import Path
from build_ape import audit,identity,publish_ape,run
from sdk_link import link_portable
from input_lock import consumption_purpose
import ape_helpers
from sdk_node_format import regular_case
MODES=('cache','isolation','arguments','esm-held','esm-selection','esm-selection-held','count','json','metadata','resolver-count','legacy-held','resolver-byte','native','cached-miss','lookup-paths','retention','pending','stop','held')
def compile_consumers(args,report,directory,tree,helpers,sdk,work,output):
 for name,probe in [('qaplet-node-package-host',False),('qaplet-node-package-fault',True)]:
  here=work/name;(here/'tmp').mkdir(parents=True);env=dict(os.environ,TMPDIR=str(here/'tmp'),SOURCE_DATE_EPOCH='0',LC_ALL='C',TZ='UTC',BUILDLOG=str(output/(name+'.build-commands.log')))
  report.setdefault('node_package_consumers',[]).append(dict(source=identity(sdk/'host-node-package.c'),archive=identity(sdk/'lib/libqaplet.a'),include_directories=[str(sdk/'include')],private_headers=False,controlled_allocator_probe=probe))
  run(report,directory,name+'-compile',[tree/'bin/cosmocc','-Os','-D_GNU_SOURCE',*(['-DPACKAGE_ALLOCATOR_PROBE']if probe else[]),'-I'+str(sdk/'include'),'-c',sdk/'host-node-package.c','-o',here/'host.o'],args.compile_timeout,here,env)
  link_portable(args,report,directory,tree,helpers,name,[here/'host.o',sdk/'lib/libqaplet.a'],here/(name+'.com'),here,env,libraries=(*(['-Wl,--wrap=calloc']if probe else[]),'-lm','-lpthread'))
  publish_ape(here,output,name,helpers,ape_helpers.source_cache(args.helper_source_cache.resolve(),consumption_purpose('build',args.controlled_probe)));report['artifacts'].append(audit(args,report,directory,tree,name,output))
def run_supplied(args,report,directory,output,loader,fixtures):
 for mode in MODES:
  fixture=directory/('fixture-'+mode);fixture.mkdir();regular_case(report,directory,'13-c-'+mode,[*loader,output/'qaplet-node-package-host.com',mode,fixtures,fixture],'package public C: pass\n',args.timeout)
 for mode in ('fault','esm-selection-fault'):
  fixture=directory/('fixture-'+mode);fixture.mkdir();regular_case(report,directory,'13-c-'+mode,[*loader,output/'qaplet-node-package-fault.com',mode,fixtures,fixture],'package public C: pass\n',args.timeout,controlled=True)
