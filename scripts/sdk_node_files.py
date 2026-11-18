#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compile the public package-only logical-file ownership consumer on Ubuntu."""
import os,shutil
from build_ape import audit,identity,publish_ape,run
from sdk_link import link_portable
from input_lock import consumption_purpose
import ape_helpers

def compile_consumers(args,report,directory,tree,helpers,sdk,work,output):
 work.mkdir(parents=True);(work/'tmp').mkdir();env=dict(os.environ,TMPDIR=str(work/'tmp'),SOURCE_DATE_EPOCH='0',LC_ALL='C',TZ='UTC',BUILDLOG=str(output/'qaplet-node-files.build-commands.log'))
 report['node_files_consumer']={'source':identity(sdk/'host-node-files.c'),'archive':identity(sdk/'lib/libqaplet.a'),'include_directories':[str(sdk/'include')],'private_headers':False}
 run(report,directory,'files-compile',[tree/'bin/cosmocc','-Os','-D_GNU_SOURCE','-I'+str(sdk/'include'),'-c',sdk/'host-node-files.c','-o',work/'host.o'],args.compile_timeout,work,env)
 name='qaplet-node-files';link_portable(args,report,directory,tree,helpers,name,[work/'host.o',sdk/'lib/libqaplet.a'],work/(name+'.com'),work,env)
 publish_ape(work,output,name,helpers,ape_helpers.source_cache(args.helper_source_cache.resolve(),consumption_purpose('build',args.controlled_probe)))
 report['artifacts'].append(audit(args,report,directory,tree,name,output))
 probe=work/'faults';probe.mkdir();(probe/'tmp').mkdir();probe_env=dict(env,TMPDIR=str(probe/'tmp'),BUILDLOG=str(output/'qaplet-node-files-faults.build-commands.log'))
 run(report,directory,'files-faults-compile',[tree/'bin/cosmocc','-Os','-D_GNU_SOURCE','-I'+str(sdk/'include'),'-I'+str(sdk),'-c',sdk/'host-node-files-faults.c','-o',probe/'host.o'],args.compile_timeout,probe,probe_env)
 name='qaplet-node-files-faults';link_portable(args,report,directory,tree,helpers,name,[probe/'host.o',sdk/'lib/libqaplet.a'],probe/(name+'.com'),probe,probe_env,libraries=('-Wl,--wrap=close','-Wl,--wrap=read','-Wl,--wrap=pread','-Wl,--wrap=write','-Wl,--wrap=calloc','-Wl,--wrap=CloseHandle','-Wl,--wrap=UnmapViewOfFile','-Wl,--wrap=CreateFileMapping','-Wl,--wrap=CreateFile','-Wl,--wrap=ReOpenFile','-Wl,--wrap=NtReadVirtualMemory','-Wl,--wrap=FlushViewOfFile','-lm','-lpthread'))
 publish_ape(probe,output,name,helpers,ape_helpers.source_cache(args.helper_source_cache.resolve(),consumption_purpose('build',args.controlled_probe)))
 report['artifacts'].append(audit(args,report,directory,tree,name,output));shutil.copytree(sdk/'node-fs',output/'node-fs')
 report['node_files_fixtures']=[identity(p) for p in sorted((output/'node-fs').rglob('*')) if p.is_file()]
def run_supplied(args,report,directory,output,loader):
 case=output/'files-case';case.mkdir()
 command,stdout,stderr=run(report,directory,'26-public-c',[*loader,output/'qaplet-node-files.com',output/'node-fs/host-open.mjs'],args.timeout,case,expected=None)
 passed=command['exit_code']==0 and not command['timed_out'] and stdout.endswith('ownership and retirement: pass\n') and not stderr
 report['cases'].append({'case_id':'26-public-c','required':True,'status':'pass' if passed else 'fail','commands':[command],'artifact':identity(output/'qaplet-node-files.com'),'actual':{'stdout':stdout,'stderr':stderr,'exit_code':command['exit_code']},'platform_scope':report['host']['os'],'native_cleanup_complete':passed})

 for mode,fixture in [('partial','host-partial'),('uncertain','host-uncertain'),('deadline','host-deadline'),('heap','host-heap'),('native-allocation','host-native-allocation')]:
  cwd=output/('files-'+mode);cwd.mkdir();artifact=output/'qaplet-node-files-faults.com'
  command,stdout,stderr=run(report,directory,'26-controlled-'+mode,[*loader,artifact,mode,output/'node-fs'/(fixture+'.mjs')],args.timeout,cwd,expected=None)
  passed=command['exit_code']==0 and not command['timed_out'] and stdout.endswith('pass\n') and not stderr
  report['cases'].append({'case_id':'26-controlled-'+mode,'required':True,'controlled_native_fixture':mode not in ('heap','native-allocation'),'controlled_engine_fixture':mode=='heap','controlled_allocator_fixture':mode=='native-allocation','status':'pass' if passed else 'fail','commands':[command],'artifact':identity(artifact),'actual':{'stdout':stdout,'stderr':stderr,'exit_code':command['exit_code']},'native_cleanup_complete':passed and mode!='uncertain','uncertain_ownership_retained_until_process_exit':mode=='uncertain','scope':'controlled engine allocation' if mode=='heap' else 'controlled SDK calloc refusal window; no allocation ordinal/count assertion' if mode=='native-allocation' else 'controlled native OS boundary'})
