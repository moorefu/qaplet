#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Sealed package-only Path/URL ownership and separately controlled GC probes."""
import os,shutil
from build_ape import audit,identity,publish_ape,run
from input_lock import consumption_purpose
from sdk_link import link_portable
import ape_helpers

def compile_consumers(args,report,directory,tree,helpers,sdk,work,output):
    work.mkdir(parents=True);(work/'tmp').mkdir()
    env=dict(os.environ,TMPDIR=str(work/'tmp'),SOURCE_DATE_EPOCH='0',LC_ALL='C',TZ='UTC',BUILDLOG=str(output/'qaplet-node-path-url.build-commands.log'))
    for controlled in (False,True):
        name='qaplet-node-path-url'+('-gc' if controlled else '');here=work/name;here.mkdir();(here/"tmp").mkdir()
        local_env=dict(env,TMPDIR=str(here/"tmp"),BUILDLOG=str(output/(name+".build-commands.log")))
        report.setdefault('path_url_consumers',[]).append({'source':identity(sdk/'host-node-path-url.c'),'archive':identity(sdk/'lib/libqaplet.a'),'include_directories':[str(sdk/'include')],'private_headers':False,'controlled_engine_gc':controlled})
        run(report,directory,name+'-compile',[tree/'bin/cosmocc','-Os','-D_GNU_SOURCE',*(['-DURL_GC_PROBE'] if controlled else []),'-I'+str(sdk/'include'),'-c',sdk/'host-node-path-url.c','-o',here/'host.o'],args.compile_timeout,here,local_env)
        objects=[here/'host.o']
        if controlled:
            run(report,directory,name+'-observer-compile',[tree/'bin/cosmocc','-Os','-c',sdk/'host-node-path-url-gc.c','-o',here/'gc.o'],args.compile_timeout,here,local_env);objects.append(here/'gc.o')
            report['path_url_gc_probe']={'source':identity(sdk/'host-node-path-url-gc.c'),'scope':'controlled engine GC at owner public Host callback; only public snapshots, no private Qaplet fields/allocation ordinals'}
        link_portable(args,report,directory,tree,helpers,name,[*objects,sdk/'lib/libqaplet.a'],here/(name+'.com'),here,local_env,libraries=(*(['-Wl,--wrap=JS_NewRuntime2','-Wl,--wrap=JS_FreeRuntime'] if controlled else []),'-lm','-lpthread'))
        publish_ape(here,output,name,helpers,ape_helpers.source_cache(args.helper_source_cache.resolve(),consumption_purpose('build',args.controlled_probe)))
        report['artifacts'].append(audit(args,report,directory,tree,name,output))
    shutil.copytree(sdk/'node-path-url',output/'node-path-url')
    report['path_url_fixtures']=[identity(p) for p in sorted((output/'node-path-url').rglob('*')) if p.is_file()]

def run_supplied(args,report,directory,output,loader):
    for mode,fixture,controlled in [('limits','host-limits',False),('native','host-native',False),('isolation','host-isolation',False),('pending','host-pending',False),('stop','host-stop',False),('precheck-heap','host-precheck-heap',True),('heap','host-heap',True),('gc','host-gc',True)]:
        artifact=output/('qaplet-node-path-url'+('-gc' if mode=='gc' else '')+'.com')
        command,stdout,stderr=run(report,directory,'08-c-'+mode,[*loader,artifact,'--'+mode,output/'node-path-url'/(fixture+'.mjs')],args.timeout,expected=None)
        passed=command['exit_code']==0 and not command['timed_out'] and stdout.endswith('ownership and quiescent retirement: pass\n') and not stderr
        report['cases'].append({'case_id':'08-c-'+mode,'required':True,'status':'pass' if passed else 'fail','commands':[command],'artifact':identity(artifact),'fixture':identity(output/'node-path-url'/(fixture+'.mjs')),'actual':{'stdout':stdout,'stderr':stderr,'exit_code':command['exit_code']},'platform_scope':report['host']['os'],'controlled_engine_fixture':controlled,'native_cleanup_complete':passed})
