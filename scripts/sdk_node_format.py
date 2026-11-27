#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Package-only C consumers for Node formats, metadata and resource ownership."""
import os
from pathlib import Path
import signal
import subprocess
import shutil
from build_ape import audit,identity,publish_ape,run
from foundation import now
from input_lock import consumption_purpose
from sdk_link import link_portable
import ape_helpers

MODES=('repair','metadata','package-bom','deferred-formats','package-count','package-json','package-bytes','module-count',
       'source-byte','source-cache','resolver-count','resolver-byte','native-byte','warning-byte','warning-throw','warning-drain','pending','stop','entry-url','native-held','native-held-unhandled','candidate-close')
JSON_MODES = ('default', 'json', 'source', 'cache', 'count', 'handles', 'heap', 'native', 'legacy')
JSON_FAULTS = ('allocation', 'stop', 'close', 'cjs-allocation', 'cjs-stop', 'cjs-close',
               'bridge-allocation', 'bridge-stop', 'bridge-close', 'cjs-read-close',
               'bridge-read-close', 'bridge-stream', 'bridge-short')

def compile_consumers(args,report,directory,tree,helpers,sdk,work,output):
    for name,source,wrapped in (
        ('qaplet-node-format-host','host-node-format.c',()),
        ('qaplet-node-json-host','host-node-json.c',('malloc','fclose','fdopen','fread','ferror')),
        ('qaplet-node-format-faults','node-format-faults.c',('calloc','realpath','malloc')),
        ('qaplet-node-format-close','node-format-close-faults.c',('fclose','CloseHandle')),
        ('qaplet-node-format-open','node-format-open-faults.c',('open','realpath','CreateFile'))):
        here=work/name;(here/'tmp').mkdir(parents=True)
        environment=dict(os.environ,TMPDIR=str(here/'tmp'),SOURCE_DATE_EPOCH='0',LC_ALL='C',TZ='UTC',BUILDLOG=str(output/(name+'.build-commands.log')))
        report.setdefault('node_format_consumers',[]).append({'source':identity(sdk/source),'archive':identity(sdk/'lib/libqaplet.a'),
            'include_directories':[str(sdk/'include')],'private_headers':False,'wrapped_symbols':list(wrapped)})
        run(report,directory,name+'-compile',[tree/'bin/cosmocc','-Os','-D_GNU_SOURCE','-I'+str(sdk/'include'),'-c',sdk/source,'-o',here/'host.o'],args.compile_timeout,here,environment)
        link_portable(args,report,directory,tree,helpers,name,[here/'host.o',sdk/'lib/libqaplet.a'],here/(name+'.com'),here,environment,libraries=(*('-Wl,--wrap='+s for s in wrapped),'-lm','-lpthread'))
        publish_ape(here,output,name,helpers,ape_helpers.source_cache(args.helper_source_cache.resolve(),consumption_purpose('build',args.controlled_probe)))
        report['artifacts'].append(audit(args,report,directory,tree,name,output))

def regular_case(report,directory,case,argv,expected,timeout,controlled=False,uncertain=False,warning=False):
    here=directory/case;here.mkdir();(here/'stdin.bin').write_bytes(b'')
    argv=[str(value) for value in argv];started=now();timed_out=False
    with (here/'stdin.bin').open('rb') as stdin,(here/'stdout.log').open('wb') as stdout,(here/'stderr.log').open('wb') as stderr:
        options={'creationflags':subprocess.CREATE_NEW_PROCESS_GROUP} if os.name=='nt' else {'start_new_session':True}
        with subprocess.Popen(argv,cwd=here,stdin=stdin,stdout=stdout,stderr=stderr,**options) as process:
            try:process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                timed_out=True
                if os.name=='nt':
                    subprocess.run([str(Path(os.environ['SystemRoot'])/'System32/taskkill.exe'),'/PID',str(process.pid),'/T','/F'],capture_output=True,timeout=5)
                    if process.poll() is None:process.kill()
                else:os.killpg(process.pid,signal.SIGKILL)
                process.wait(timeout=5)
    command={'argv':argv,'cwd':str(here),'exit_code':process.returncode,'timed_out':timed_out,'timeout_seconds':timeout,
             'started_at':started,'finished_at':now(),'stdin':identity(here/'stdin.bin'),'stdout_log':str(here/'stdout.log'),'stderr_log':str(here/'stderr.log'),'stdio':'actual regular files'}
    report['commands'].append(command)
    stdout=(here/'stdout.log').read_text(encoding='utf-8');stderr=(here/'stderr.log').read_text(encoding='utf-8')
    diagnostic_ok=('Warning:' in stderr and 'MODULE_TYPELESS_PACKAGE_JSON' in stderr) if warning else not stderr
    passed=process.returncode==0 and not timed_out and stdout==expected and diagnostic_ok
    report['cases'].append({'case_id':case,'required':True,'status':'pass' if passed else 'fail','commands':[command],
        'controlled_system_fixture':controlled,'native_cleanup_complete':passed and not uncertain,'unknown_ownership_retained':passed and uncertain,
        'actual':{'exit_code':process.returncode,'stdout':stdout,'stderr':stderr}})

def run_supplied(args,report,directory,output,loader,fixtures):
    for mode in (*JSON_MODES, *JSON_FAULTS):
        regular_case(report,directory,'15-c-json-'+mode,[*loader,output/'qaplet-node-json-host.com',mode],
                     'JSON public C: pass\n',args.timeout,controlled=mode in JSON_FAULTS,uncertain=mode.endswith('close'))
    for mode in MODES:
        fixture=directory/('fixture-'+mode);fixture.mkdir()
        regular_case(report,directory,'12-c-'+mode,[*loader,output/'qaplet-node-format-host.com',mode,fixture],'format public C: pass\n',args.timeout,warning=mode=='warning-drain')
    if os.name!='nt':
        for mode in ('warning-drain-stop','warning-drain-deadline','warning-drain-error'):
            fixture=directory/('fixture-'+mode);fixture.mkdir()
            regular_case(report,directory,'12-c-'+mode,[*loader,output/'qaplet-node-format-host.com',mode,fixture],'format public C: pass\n',args.timeout,controlled=True)
    else:
        report.setdefault('not_run',[]).append({'case_id':'12-c-warning-drain-pipe','platform':'POSIX','reason':'Owned full/broken nonblocking pipe is a separate actual POSIX fixture; Windows consumes regular-file output case'})
    for mode in ('calloc','realpath','malloc'):
        regular_case(report,directory,'12-c-allocation-'+mode,[*loader,output/'qaplet-node-format-faults.com',mode,fixtures/('host-promise-allocation.mjs' if mode=='malloc' else 'host-os-enomem.mjs' if mode=='realpath' else 'host-allocation.mjs')],'format controlled OS ENOMEM recovery: pass\n' if mode=='realpath' else 'format controlled allocation first cause: pass\n',args.timeout,controlled=True)
    for mode in ('source','package','cjs'):
        fixture=fixtures/('host-open-'+mode+('.cjs' if mode=='cjs' else '.mjs'))
        regular_case(report,directory,'12-c-open-'+mode,[*loader,output/'qaplet-node-format-open.com',mode,fixture],'format controlled open refusal preserves actual handle metrics: pass\n',args.timeout,controlled=True)
    if os.name=='nt':
        for mode in ('denied','sharing','memory'):
            regular_case(report,directory,'12-c-open-windows-'+mode,[*loader,output/'qaplet-node-format-open.com','windows-'+mode,fixtures/('host-open-windows-'+mode+'.mjs')],'format controlled open refusal preserves actual handle metrics: pass\n',args.timeout,controlled=True)
        regular_case(report,directory,'12-c-open-canonical', [*loader,output/'qaplet-node-format-open.com','canonical',fixtures/'host-open-canonical.mjs'],'format controlled open refusal preserves actual handle metrics: pass\n',args.timeout,controlled=True)
    else:
        report.setdefault('not_run',[]).append({'case_id':'12-c-open-canonical','platform':'Windows','reason':'Controlled named realpath ENOLINK then CreateFile refusal; not an actual junction or Linux behavior'})
    for mode in ('source','package'):
        regular_case(report,directory,'12-c-close-'+mode,[*loader,output/'qaplet-node-format-close.com',mode,fixtures/('host-close-'+mode+'.mjs')],'format controlled close ownership retained: pass\n',args.timeout,controlled=True,uncertain=True)
    if os.name=='nt':
        here=directory/'canonical-fixture';(here/'real').mkdir(parents=True)
        for source,target in ((fixtures/'host-close-canonical.mjs',here/'entry.mjs'),(fixtures/'fault-target.mjs',here/'real/fault-target.mjs')):
            shutil.copyfile(source,target)
            if identity(source)['sha256']!=identity(target)['sha256']:raise ValueError('Canonical fixture copy changed')
        link=here/'canonical-link';target=here/'real'
        if not target.resolve().is_relative_to(here.resolve()):raise ValueError('Junction target must stay inside the owned fixture')
        command=['cmd','/c','mklink','/J',str(link),str(target)]
        result=subprocess.run(command,capture_output=True,timeout=10)
        (here/'junction.stdout').write_bytes(result.stdout);(here/'junction.stderr').write_bytes(result.stderr)
        if result.returncode or link.resolve()!=target.resolve():raise ValueError('Actual owned Windows junction creation failed')
        report['canonical_junction']={'argv':command,'exit_code':result.returncode,'target':str(target),'link':str(link),'fixture':identity(here/'entry.mjs')}
        regular_case(report,directory,'12-c-close-canonical',[*loader,output/'qaplet-node-format-close.com','canonical',here/'entry.mjs'],'format controlled close ownership retained: pass\n',args.timeout,controlled=True,uncertain=True)
    else:
        report.setdefault('not_run',[]).append({'case_id':'12-c-close-canonical','platform':'Windows','reason':'Actual Windows canonical-handle ownership is a separate platform run'})
