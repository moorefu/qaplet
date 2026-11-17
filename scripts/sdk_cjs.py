#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""CJS public C consumers built from the sealed SDK outside the source tree."""
import os
from build_ape import audit, identity, publish_ape, run
from input_lock import consumption_purpose
from sdk_link import link_portable
import ape_helpers


def compile_consumers(args, report, directory, tree, helpers, sdk, work, output):
    for name, source, wrapped in (('qaplet-cjs-host', 'host-m3-cjs.c', ()),
                                   ('qaplet-cjs-faults', 'm3-cjs-faults.c', ('calloc',))):
        here=work/name
        (here/'tmp').mkdir(parents=True)
        env=dict(os.environ,TMPDIR=str(here/'tmp'),SOURCE_DATE_EPOCH='0',LC_ALL='C',TZ='UTC',
                 BUILDLOG=str(output/(name+'.build-commands.log')))
        report.setdefault('cjs_consumers',[]).append({'source':identity(sdk/source),'archive':identity(sdk/'lib/libqaplet.a'),
            'include_directories':[str(sdk/'include')],'private_headers':False,'wrapped_symbols':list(wrapped),
            'controlled_allocator_fixture':bool(wrapped)})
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
