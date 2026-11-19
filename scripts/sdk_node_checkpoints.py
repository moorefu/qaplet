#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compile and execute the sealed-package public Node checkpoint consumer."""
import os
from build_ape import audit,identity,publish_ape,run
from input_lock import consumption_purpose
from sdk_link import link_portable
from sdk_node_format import regular_case
import ape_helpers
CASES={'quota-small':'quota-mixed.mjs','quota-roomy':'quota-mixed.mjs','infinite':'infinite.cjs','delivery-ledger':'delivery-ledger.mjs','exact':'exact.cjs','over-limit':'exact.cjs','held-stop':'held-stop.mjs','held-exception':'held-exception.mjs','reuse':'reuse-work.mjs','cross-ledger':'reuse-work.mjs','native-queue':'native-queue.mjs','logical-io':'held-io.mjs','limits':'exact.cjs','cjs-promise-export':'cjs-promise-export.cjs','cjs-rejected-export':'cjs-rejected-export.cjs','cjs-handled-export':'cjs-handled-export.cjs','uncaught-tick':'host-uncaught-tick.mjs','uncaught-microtask':'host-uncaught-microtask.mjs','handled-rejection':'handled-rejection.mjs'}
def compile_consumers(args,report,directory,tree,helpers,sdk,work,output):
 for name,source,wrapped in [('qaplet-node-checkpoints','host-node-checkpoints.c',()),('qaplet-node-checkpoint-faults','node-checkpoint-faults.c',('calloc','malloc'))]:
  here=work/name;(here/'tmp').mkdir(parents=True)
  environment=dict(os.environ,TMPDIR=str(here/'tmp'),SOURCE_DATE_EPOCH='0',LC_ALL='C',TZ='UTC',BUILDLOG=str(output/(name+'.build-commands.log')))
  report.setdefault('node_checkpoint_consumers',[]).append({'source':identity(sdk/source),'archive':identity(sdk/'lib/libqaplet.a'),'include_directories':[str(sdk/'include')],'private_headers':False,'wrapped_symbols':list(wrapped)})
  run(report,directory,name+'-compile',[tree/'bin/cosmocc','-Os','-D_GNU_SOURCE','-I'+str(sdk/'include'),'-c',sdk/source,'-o',here/'host.o'],args.compile_timeout,here,environment)
  link_portable(args,report,directory,tree,helpers,name,[here/'host.o',sdk/'lib/libqaplet.a'],here/(name+'.com'),here,environment,libraries=(*('-Wl,--wrap='+symbol for symbol in wrapped),'-lm','-lpthread'))
  publish_ape(here,output,name,helpers,ape_helpers.source_cache(args.helper_source_cache.resolve(),consumption_purpose('build',args.controlled_probe)))
  report['artifacts'].append(audit(args,report,directory,tree,name,output))
def run_supplied(args,report,directory,output,loader,fixtures):
 for mode,fixture in CASES.items():
  expected=('\x11'*65536 if mode=='logical-io' else '')+'checkpoint public C: pass\n'
  regular_case(report,directory,'16-c-'+mode,[*loader,output/'qaplet-node-checkpoints.com',mode,fixtures/fixture],expected,args.timeout,controlled=mode in ('held-stop','held-exception'))
 for mode in ('native','engine'):
  regular_case(report,directory,'16-c-allocation-'+mode,[*loader,output/'qaplet-node-checkpoint-faults.com',mode,fixtures/('allocation-'+mode+'.mjs')],'checkpoint controlled allocation first cause; observed NULL: pass\n',args.timeout,controlled=True)
