#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Consume exact Ubuntu-supplied public C bytes on either actual host."""
import argparse,json,platform,shutil,tempfile
from pathlib import Path
from node_files_acceptance import run,identity

def main():
 p=argparse.ArgumentParser();p.add_argument('--artifacts',type=Path,required=True);p.add_argument('--loader',type=Path);p.add_argument('--output-dir',type=Path,required=True);p.add_argument('--case',action='append');a=p.parse_args();a.output_dir=a.output_dir.resolve();a.output_dir.mkdir(parents=True,exist_ok=False);a.artifacts=a.artifacts.resolve()
 report={'schema':'qaplet.m3.files.public-c.v1','scope':'supplied package-only ordinary consumer with separately marked controlled native/engine cases','runner':identity(__file__),'host':platform.platform(),'windows_only_cases_not_run':(['windows-os','windows-map-failure','windows-copy-failure','windows-flush','windows-deadline','windows-section','windows-resize-section','windows-unmap','windows-staging-close','windows-reopen-failure','windows-reopen-unsupported'] if platform.system()!='Windows' else []),'cases':[]}
 for name in a.case or ['ordinary','partial','uncertain','deadline','heap','native-allocation']+(['windows-os','windows-map-failure','windows-copy-failure','windows-flush','windows-deadline','windows-section','windows-resize-section','windows-unmap','windows-staging-close','windows-reopen-failure','windows-reopen-unsupported'] if platform.system()=='Windows' else []):
  fixture='host-'+({'ordinary':'open'}.get(name,name))+'.mjs';binary=a.artifacts/('qaplet-node-files'+('' if name=='ordinary' else '-faults')+'.com');f=a.artifacts/'node-fs'/fixture
  cwd=Path(tempfile.mkdtemp(prefix='qaplet-26-c-'+name+'-'));command=run([*([a.loader] if a.loader else []),binary,*([] if name=='ordinary' else [name]),f],a.output_dir,name,cwd)
  retained=a.output_dir/(name+'-retained');shutil.copytree(cwd,retained);shutil.rmtree(cwd)
  passed=command['exit_code']==0 and not command['timed_out'] and command['stderr']['size_bytes']==0 and Path(command['stdout']['path']).read_bytes().endswith(b'pass\n')
  report['cases'].append({'id':'26-c-'+name,'status':'pass' if passed else 'fail','controlled_native_fixture':name not in ('ordinary','heap','native-allocation'),'actual_os_readback_and_native_call_inputs':name=='windows-os','controlled_engine_fixture':name=='heap','controlled_allocator_fixture':name=='native-allocation','artifact':identity(binary),'fixture':identity(f),'command':command,'native_cleanup_complete':passed and name not in ('uncertain','windows-section','windows-resize-section','windows-unmap','windows-staging-close'),'uncertain_retained_until_process_exit':name in ('uncertain','windows-section','windows-resize-section','windows-unmap','windows-staging-close'),'temporary_to_retained_map':{'temporary':str(cwd),'retained':str(retained)},'owned_case_directory_removed':not cwd.exists()})
 report['status']='pass' if all(c['status']=='pass' for c in report['cases']) else 'fail';(a.output_dir/'report.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n');print(report['status']);return int(report['status']!='pass')
if __name__=='__main__':raise SystemExit(main())
