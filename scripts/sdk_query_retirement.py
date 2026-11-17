#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Targeted public C/helper-exit probes against explicitly supplied SDK bytes.

The controlled variant wraps only pthread_create to hold native TLS exit. This
entry does not rebuild an SDK or promote an SDK supplier to a new source head.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from types import SimpleNamespace

import ape_helpers
from build_ape import identity, publish_ape, run
from foundation import host_facts, now
from input_lock import consumption_purpose
from sdk_link import link_portable


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--producer',type=Path,required=True)
    parser.add_argument('--sdk',type=Path,required=True)
    parser.add_argument('--source',type=Path,required=True)
    parser.add_argument('--output-dir',type=Path,required=True)
    parser.add_argument('--cache-root',type=Path,required=True)
    args=parser.parse_args()
    producer=json.loads(args.producer.read_text(encoding='utf-8'))
    tree=Path(producer['native_toolchain']['tree']);helpers=producer['portable_helpers']
    output=args.output_dir.resolve();output.mkdir(parents=True,exist_ok=False)
    logs=output/'logs';logs.mkdir()
    options=SimpleNamespace(compile_timeout=300,timeout=30,controlled_probe=False)
    report=dict(scope='targeted public SDK query; controlled native exit separately labelled',host=host_facts(),
                producer=identity(args.producer),source=identity(args.source),commands=[],cases=[],artifacts=[])
    # Reusable build intermediates share the repository-root cache; the public
    # inputs are copied to an external temp directory before compilation.
    cache=args.cache_root.resolve()
    work=cache/'query-retirement'/output.name;work.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(prefix='qaplet-query-sdk-') as temporary:
        sdk=Path(temporary)/'sdk';(sdk/'include').mkdir(parents=True)
        shutil.copyfile(args.sdk/'include/qaplet.h',sdk/'include/qaplet.h')
        shutil.copytree(args.sdk/'lib',sdk/'lib')
        shutil.copyfile(args.source,sdk/'query.c')
        report['public_inputs']=[identity(sdk/'include/qaplet.h'),identity(sdk/'lib/libqaplet.a'),identity(sdk/'query.c')]
        try:
            for controlled in (False,True):
                name='controlled-exit' if controlled else 'public-cancel'
                here=work/name;(here/'tmp').mkdir(parents=True)
                env=dict(os.environ,TMPDIR=str(here/'tmp'),SOURCE_DATE_EPOCH='0',LC_ALL='C',TZ='UTC',BUILDLOG=str(output/(name+'.build.log')))
                run(report,logs,name+'-compile',[tree/'bin/cosmocc','-Os','-D_GNU_SOURCE',*(['-DQUERY_EXIT_GATE'] if controlled else []),'-I'+str(sdk/'include'),'-c',sdk/'query.c','-o',here/'query.o'],300,here,env)
                link_portable(options,report,logs,tree,helpers,name,[here/'query.o',sdk/'lib/libqaplet.a'],here/(name+'.com'),here,env,libraries=(*(['-Wl,--wrap=pthread_create'] if controlled else []),'-lm','-lpthread'))
                publish_ape(here,output,name,helpers,ape_helpers.source_cache(cache/'sources/ape-loader',consumption_purpose('build',False)))
                # The probe's public standard-stream contract requires actual
                # inherited synchronous files, including on Windows consumers.
                argv=[str(tree/'bin/ape-x86_64.elf'),str(output/(name+'.com'))]
                (logs/(name+'.stdin.bin')).write_bytes(b'');started=now()
                with (logs/(name+'.stdin.bin')).open('rb') as fi,(logs/(name+'.stdout.log')).open('wb') as fo,(logs/(name+'.stderr.log')).open('wb') as fe:
                    process=subprocess.run(argv,stdin=fi,stdout=fo,stderr=fe,timeout=30)
                stdout=(logs/(name+'.stdout.log')).read_text(encoding='utf-8')
                stderr=(logs/(name+'.stderr.log')).read_text(encoding='utf-8')
                record=dict(argv=argv,exit_code=process.returncode,started_at=started,finished_at=now(),
                    stdio_profile='actual inherited synchronous files',stdout_log=str(logs/(name+'.stdout.log')),stderr_log=str(logs/(name+'.stderr.log')))
                report['commands'].append(record)
                report['cases'].append(dict(case_id=name,controlled_system_boundary=controlled,wrapped_symbols=['pthread_create'] if controlled else [],status='pass' if record['exit_code']==0 else 'fail',stdout=stdout,stderr=stderr))
                print(name,record['exit_code'],stdout,stderr,flush=True)
        finally:
            (output/'report.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    return int(any(case['status']!='pass' for case in report['cases']))


if __name__=='__main__':
    raise SystemExit(main())
