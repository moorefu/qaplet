#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Synchronize selected provider facts without promoting platform results."""
import json
from pathlib import Path
from node_path_url_types import IMPLEMENTED
ROOT=Path(__file__).resolve().parents[1]
def main():
    file=ROOT/'compat/matrix.json';m=json.loads(file.read_bytes())
    for b in m['builtins']:
        if b['id'] in ('node:path','node:path/posix','node:path/win32'):b.update(registered=True,provider='path')
        if b['id']=='node:url':b.update(registered=True,provider='url')
    # Keep the path/URL section in place when regenerating a populated matrix.
    positions = {key: next((i for i, item in enumerate(m[key]) if item['id'].startswith('08-')), len(m[key]))
                 for key in ('entries', 'cases')}
    legacy_cases = {
        'm45-proxy-from-env-url-parse': 'public node:url legacy parse fields exercised by the fixed proxy-from-env compatibility sample',
        'm45-url-parse-budget': 'M4.5 legacy URL compatibility and resource boundary fixture; product execution remains separate from Node bundle checks',
    }
    extra_cases = {item['id']: [case for case in item['cases']
                                if not case.startswith('08-') and case not in legacy_cases]
                   for item in m['entries'] if item['id'].startswith('08-')}
    m['entries']=[e for e in m['entries'] if not e['id'].startswith('08-')]
    m['cases']=[c for c in m['cases'] if not c['id'].startswith('08-') and c['id'] not in legacy_cases]
    for path in sorted((ROOT/'tests/fixtures/node-path-url').glob('*')):
        if path.stem in legacy_cases or path.suffix not in ('.mjs','.cjs') or path.name.startswith(('host-','support-')):continue
        m['cases'].append({'id':'08-'+path.stem,'source':path.relative_to(ROOT).as_posix(),'seam':'controlled public JS intrinsic hardening, separately labelled' if path.stem.startswith('controlled-') else 'unchanged public file CLI and fixed Node Oracle; explicit profile differences named in the fixture'})
    for name, seam in legacy_cases.items():
        m['cases'].append({'id':name,'source':f'tests/fixtures/node-path-url/{name}.mjs','seam':seam})
    for mode in ('limits','native','isolation','pending','stop','precheck-heap','heap','gc'):
        m['cases'].append({'id':'08-c-'+mode,'source':'tests/native/sdk_node_path_url.c','seam':'sealed package-only public header/archive; '+('separately controlled GC/heap probe' if mode in ('gc','heap','precheck-heap') else 'actual configured public ownership and close/quiescence')})
    for case in ('review-codec-private-state','review-decoder-volatile'):
        identity='09-'+case
        if not any(c['id']==identity for c in m['cases']):m['cases'].append({'id':identity,'source':'tests/fixtures/node-buffer/'+case+'.mjs','seam':'unchanged public codec fixture and fixed Node Oracle; dependent 08 hardening/semantic regression'})
    def entry(identity,module,dimension,name,shape,declaration,cases,difference):
        m['entries'].append({'id':identity,'module':module,'dimension':dimension,'path':name,'modes':['node'],'profiles':['qaplet-node-initial'],'platforms':['all'],'status':'partial','execution':'not_run','shape':shape,'callable':shape=='function','declaration':declaration,'cases':cases+extra_cases.get(identity, []),'difference':difference,'evidence':[]})
    path_difference='Selected Node v24.21.0 lexical methods; UTF-8 path cap default 32 KiB/configured. Lone surrogates: TypeError/ERR_INVALID_ARG_VALUE; NUL: lexical data; private cwd/per-drive view; other platforms not_run.'
    url_difference='Private UTF-8 graph: whatwg-url 17.1.2, tr46 6.0.0 Unicode17, punycode 2.3.1; own Node facade with 17.3 query-sync fix. URL/params: USVString; malformed form decoding: replacement. No Blob registry/validation extras. Platform evidence case-specific; unrun targets not_run.'
    for (module,name),(shape,declaration) in IMPLEMENTED.items():
        if module.startswith('node:path'):
            cases=['08-path-lexical','08-path-errors'] if shape=='function' else ['08-identity','08-identity-cjs']
            if name=='normalize':cases+=['08-path-normalize']
            if name in ('resolve','relative','toNamespacedPath'):cases+=['08-path-resolution']
            difference=path_difference
        else:
            cases=['08-params','08-url-errors'] if name.startswith('URLSearchParams.prototype.') else ['08-url-mutators','08-url-representative'] if name.startswith('URL.prototype.') else ['08-file-conversion','08-file-errors','08-file-getters'] if name in ('fileURLToPath','pathToFileURL') else ['08-identity','08-identity-cjs','08-url-construction']
            difference=url_difference
            if name=='format':
                cases=['08-identity','08-url-format','m45-url-parse-budget']
                difference='Common legacy request fields, strings via the bounded legacy parser and unmodified WHATWG URLs. No query-object conversion or WHATWG formatting options. Output subject to path_bytes.'
            if name=='parse':
                cases=list(legacy_cases)
                difference='Common legacy decomposition fields are provided for absolute and relative URLs, including protocol-relative, opaque-scheme, authentication, empty-query and empty-fragment cases. The current runtime path_bytes input bound is a single total input budget for the complete legacy URL text, without independent component caps. Query-string object conversion and the broader deprecated url module surface remain unsupported.'
        entry('08-'+module.replace(':','-').replace('/','-')+'-'+name.replace('.','-'),module,'method' if '.prototype.' in name else 'export',name,shape,declaration,cases,difference)
    entry('08-path-data-budgets','node:path','profile','finite strict path data','object','',['08-path-budgets','08-c-limits','08-c-native','08-c-precheck-heap'],'Path prechecks throw recoverable RangeError/ERR_QAPLET_LIMIT; raw Buffer paths are rejected. UTF-16 lower-bound check precedes any bounded UTF-8 temporary. Native allocations retain the existing finite instance cap; SDK/engine allocator refusal is independently fatal. Helpers do not promise OS acceptance.')
    entry('08-url-coupled-ownership','node:url','profile','finite URL/query graphs and ownership','object','',['08-path-budgets','08-c-isolation','08-c-pending','08-c-stop','08-c-heap','08-c-gc','08-controlled-intrinsics'],'Parser, params, codecs and temporary data remain under actual engine/backing/native budgets. Legacy url.parse uses path_bytes as one total input budget, with component accounting documented in ADR 0022. Associated graphs use private JS fields and ordinary cycle-collectible links, no host instance roots; controlled GC is separate from ordinary close/quiescence and negative retained-owner evidence.')
    entry('08-url-windows-options','node:url','option','file conversion options.windows','object','',['08-file-conversion','08-file-errors','08-file-getters','08-windows-current'],'Explicit style is distinct from the actual host/current instance cwd. Runtime nullish selection and semantic getter order follow the fixed Oracle. Existing Windows C/D/root-relative/localhost UNC are a separate actual-host case; lexical UNC alone proves no OS access.')
    for e in m['entries']:
        if e['module']=='global' and e['path'] in ('TextDecoder.constructor.fatal','TextDecoder.constructor.ignoreBOM'):
            for identity in ('09-review-codec-private-state','09-review-decoder-volatile'):
                if identity not in e['cases']:e['cases'].append(identity)
            text=' Fixed Oracle constructor getter sequence is fatal/ignoreBOM/ignoreBOM/fatal; queried flags use the first values, UTF-8 decoding the second, UTF-16LE decoding the first. Second-getter throws propagate. Private/default dictionaries have null prototypes; explicit option getters remain semantic.'
            if text not in e['difference']:e['difference']+=text
    for key, position in positions.items():
        def belongs(item):
            return item['id'].startswith('08-') or item['id'] in legacy_cases
        rows = [row for row in m[key] if not belongs(row)]
        rows[position:position] = [row for row in m[key] if belongs(row)]
        m[key] = rows
    file.write_text(json.dumps(m,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')
if __name__=='__main__':main()
