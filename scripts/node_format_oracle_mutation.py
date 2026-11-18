#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Run the packaged C consumer's exact mutation fixtures in original Node.

Only the Oracle host adapter uses node:fs. Target module bytes and driver
assertions are extracted from the sealed public C consumer source;
Qaplet receives those same bytes through its existing declared Host module.
"""
import argparse
import ast
import json
import os
from pathlib import Path
import re
from node_buffer_acceptance import FLAGS, NODE_ENVIRONMENT_VARIABLES, identity, run

LITERAL = r'"(?:[^"\\]|\\.)*"'
def literal(value):
    return ''.join(ast.literal_eval(item) for item in re.findall(LITERAL, value))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--oracle', type=Path, required=True)
    parser.add_argument('--consumer-source', type=Path, required=True)
    parser.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args()
    out = args.output_dir.resolve(); out.mkdir(parents=True, exist_ok=False)
    source = args.consumer_source.read_text(encoding='utf-8')
    report = {'scope': 'original-Node-actual-package-and-built-ESM-job-mutation',
              'oracle': identity(args.oracle), 'consumer_source': identity(args.consumer_source),
              'oracle_flags': FLAGS, 'cleared_environment_variables': list(NODE_ENVIRONMENT_VARIABLES),
              'host_adapter': identity(Path(__file__)), 'cases': []}
    for mode in ('repair', 'metadata'):
        section = source.split('static int ' + mode + '(state *s){', 1)[1].split('\nstatic int ', 1)[0]
        source_start = section.index('const char *source=') + len('const char *source=')
        driver = literal(section[source_start:section.index(';\n', source_start)])
        fixture = out / ('fixture-' + mode); fixture.mkdir()
        inputs = []
        if mode == 'metadata':
            for name in ('present', 'absent', 'invalid', 'cache'):
                (fixture / name).mkdir()
        for match in re.finditer(r'write_file\(s,(' + LITERAL + r'),((?:' + LITERAL + r'\s*)+)\)', section):
            name, body = literal(match[1]), literal(match[2])
            path = fixture / name; path.write_bytes(body.encode('utf-8')); inputs.append(identity(path))
        entry = fixture / ('entry.mjs' if mode == 'repair' else 'entry.cjs')
        original_driver = out / (mode + '-public-C-driver.js')
        original_driver.write_bytes(driver.encode('utf-8'))
        entry.write_bytes(driver.encode('utf-8')); inputs.append(identity(entry))
        # The Host action changes exactly the target files changed by act() in
        # the public C consumer; no filesystem API is added to product modules.
        adapter = fixture / 'oracle-host.mjs'
        adapter.write_text("import {writeFileSync} from 'node:fs';let repairs=0,observations=0;const write=(name,body)=>writeFileSync(new URL(name,import.meta.url),body);export const act=(word)=>{if(word==='repair'){write('syntax.js','export const value=42;\\n');write('missing-child.mjs','export const value=43;\\n');write('named-child.mjs','export const missing=44;\\n');write('evaluation.mjs','export const value=45;\\n');++repairs;}else if(word==='metadata'){for(const [name,type]of [['present','commonjs'],['absent','module'],['invalid','commonjs'],['cache','module']])write(name+'/package.json',JSON.stringify({type})+'\\n');++repairs;}else if(word==='observe'){if(repairs!==1||++observations!==1)throw Error('Oracle host action sequence');console.log(JSON.stringify({repairs,observations,nameGetterReads:globalThis.errorReads}));}else throw Error('unexpected Oracle host action');};process.on('exit',()=>{if(repairs!==1||observations!==1)process.exitCode=1;});\n", encoding='utf-8', newline='\n')
        environment = dict(os.environ, QAPLET_FORMAT_HOST=adapter.as_uri(), QAPLET_FORMAT_ORACLE='1')
        result = run([args.oracle, *FLAGS, entry], out, mode, env=environment)
        observed = json.loads(Path(result['stdout']['path']).read_text(encoding='utf-8')) if result['exit_code'] == 0 else None
        passed = result['exit_code'] == 0 and not result['timed_out'] and result['stderr']['size_bytes'] == 0 and observed is not None
        after = [identity(path) for path in fixture.rglob('*') if path.is_file() and path != adapter]
        report['cases'].append({'id': mode, 'target_inputs_before_mutation': inputs, 'public_C_driver': identity(original_driver),
                               'driver_adapter': 'None: same driver bytes; explicit public environment bridge selects the Oracle Host module',
                               'environment_overrides': {key: environment[key] for key in ('QAPLET_FORMAT_HOST','QAPLET_FORMAT_ORACLE')}, 'observed': observed,
                               'target_inputs_after_mutation': after, 'oracle_host_adapter': identity(adapter),
                               'oracle': result, 'status': 'pass' if passed else 'fail'})
    report['status'] = 'pass' if all(case['status']=='pass' for case in report['cases']) else 'fail'
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(report['status']); return 0 if report['status']=='pass' else 1

if __name__=='__main__':
    raise SystemExit(main())
