#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Validate the capability source and generate bounded product data/declarations.

No Node, npm, network, or engine execution is needed. New providers must add a
real C loader and its implemented export kinds before declaring callables.
"""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Supply-time display cap only; no Runtime heap/native/queue limit is widened.
STATIC_CAPABILITIES_LIMIT = 524288
STACK_CAPTURE_DECLARATION = '(target: object, constructorOpt?: Function) => void'


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def schema_check(value, schema, where='$'):
    """The deliberately small, closed vocabulary used by matrix.schema.json."""
    types = {'object': dict, 'array': list, 'string': str, 'boolean': bool, 'integer': int}
    if 'type' in schema and type(value) is not types[schema['type']]:
        raise ValueError(where + ': incorrect type')
    if 'enum' in schema and value not in schema['enum']:
        raise ValueError(where + ': invalid enum')
    if 'const' in schema and value != schema['const']:
        raise ValueError(where + ': incorrect constant')
    if isinstance(value, dict):
        if set(schema.get('required', ())) - value.keys():
            raise ValueError(where + ': missing required field')
        props = schema.get('properties', {})
        if schema.get('additionalProperties') is False and value.keys() - props.keys():
            raise ValueError(where + ': unknown field')
        for key in value.keys() & props.keys():
            schema_check(value[key], props[key], where + '.' + key)
    if isinstance(value, list):
        if len(value) < schema.get('minItems', 0):
            raise ValueError(where + ': empty list')
        if schema.get('uniqueItems') and len({json.dumps(v, sort_keys=True) for v in value}) != len(value):
            raise ValueError(where + ': duplicate item')
        for i, item in enumerate(value):
            schema_check(item, schema.get('items', {}), where + '[' + str(i) + ']')


def controlled_or_probe(record):
    """Classify the current producers' report/case markers at their own scope.

    Do not scan nested consumer inventories: an ordinary case in a mixed report
    is still usable when only a sibling case uses a controlled recipe. This is
    an admission guard, not the strict evidence reader or source authentication.
    """
    scope = record.get('scope', '').lower()
    return (any(marker in scope for marker in ('controlled', 'probe')) or
            any(value and (key == 'probe' or key.startswith('controlled_') or '_controlled_' in key)
                for key, value in record.items()))


CJS_RESOLVE = {
    'require.resolve': ('method', 'function', '(specifier: string, options?: QapletRequireResolveOptions) => string'),
    'require.resolve.paths': ('method', 'function', '(specifier: string) => string[] | null'),
    'require.resolve.options.paths': ('option', 'array', 'string[]'),
}


CRYPTO_EXPORTS = {
    "createHash": ("function", '(algorithm: `${"s"|"S"}${"h"|"H"}${"a"|"A"}${""|"-"}256`) => QapletSHA256'),
    "default": ("object", "{ createHash: typeof createHash }"),
}


_CODEC_MODE = '"gzip" | "gunzip" | "xz"'
_CODEC_OPTIONS = '{ maxOutputBytes?: number; signal?: AbortSignal }'
_ARCHIVE_LIMITS = ('{ maxInputBytes?: number; maxDecodedBytes?: number; maxFileBytes?: number; '
                   'maxEntries?: number; maxDepth?: number; maxXzMemoryBytes?: number }')
_ARCHIVE_OPTIONS = (_ARCHIVE_LIMITS + ' & { allowSymlinks?: boolean; maxBytes?: number; maxNodes?: number; '
                    'signal?: AbortSignal; onEntry?: (entry: { name: string; type: "file" | "dir" | "symlink"; '
                    'size: number; target: string | null; mode: number }) => void }')
_ARCHIVE_INSPECT = (_ARCHIVE_OPTIONS + ' & ({ policy?: "portable"; destination?: string; sha256?: string } | '
                    '{ policy: "target"; destination: string; sha256: string })')
_ARCHIVE_EXTRACT = (_ARCHIVE_OPTIONS + ' & { policy?: "portable" | "target"; destination?: string; sha256: string }')
_ARCHIVE_REPORT = ('{ entries: number; bytes: number; files: number; directories: number; '
                   'links: number; sha256: string; caseSensitive?: boolean }')
_RESOURCE_POSITION = 'number | bigint'
_RESOURCE_INFO = ('{ readonly name: string; readonly size: number; readonly offset: bigint; readonly method: "STORE"; '
                  'readonly sha256: string; readonly fileSize: number; readonly block: 262144; '
                  'readonly maxReaders: 2; readonly external: boolean; '
                  'readonly backend: "FILEMAP" | "ReadFile-at" | "pread" }')
_RESOURCE_USAGE = ('{ loaded: number; active: number; peak: number; windows: number; '
                   'readBytes: number; reads: number')
_RESOURCE_READ = (f'(start: {_RESOURCE_POSITION}, length: {_RESOURCE_POSITION}, '
                  'options?: { signal?: AbortSignal }): Promise<QapletBuffer>')
_RESOURCE_READER = (f'{{ readonly info: {_RESOURCE_INFO}; readonly size: number; '
                    f'stat(): {_RESOURCE_INFO}; '
                    f'read{_RESOURCE_READ}; readAt{_RESOURCE_READ}; '
                    f'stream(start?: {_RESOURCE_POSITION}, length?: {_RESOURCE_POSITION}, '
                    'options?: { signal?: AbortSignal }): AsyncGenerator<QapletBuffer, void, unknown>; '
                    f'stats(): {_RESOURCE_USAGE} }}; resourceUsage(): Readonly<{_RESOURCE_USAGE}; '
                    'cachedBytes: number; cacheBudget: number; inFlightBytes: number; '
                    'peakInFlightBytes: number; returnedBytes: number; closing: boolean }>; close(): Promise<void> }')
INSTALLER_EXPORTS = {
    'qaplet:fs': {
        'lockSync': '(path: string) => { close(): void }',
        'syncDirectorySync': '(path: string) => void',
        'replaceSync': '(source: string, destination: string) => void',
        'chmodSync': '(path: string, mode: number) => void',
        'symlinkSync': '(target: string, path: string) => void',
        'readlinkSync': '(path: string) => string',
        'mkdtempSync': '(prefix: string) => string',
        'copyFileSync': '(source: string, destination: string) => void',
        'cpSync': '(source: string, destination: string, options?: { recursive?: boolean }) => void',
        'openResource': ('(index: unknown, name: string, options?: { positional?: boolean; signal?: AbortSignal }) => '
                         f'Promise<{_RESOURCE_READER}>'),
    },
    'qaplet:compression': {
        'createCodec': (f'(mode: {_CODEC_MODE}, options?: {_CODEC_OPTIONS}) => '
                        '{ process(chunk: Uint8Array, emit: (chunk: QapletBuffer) => void): void; '
                        'finish(emit: (chunk: QapletBuffer) => void): void; close(): void }'),
        'codecFileSync': (f'(mode: {_CODEC_MODE}, source: string, destination: string, '
                          f'options?: {_CODEC_OPTIONS}) => number'),
    },
    'qaplet:archive': {
        'inspectSync': f'(archive: string | {_RESOURCE_READER}, options?: {_ARCHIVE_INSPECT}) => {_ARCHIVE_REPORT}',
        'extractSync': (f'(archive: string | {_RESOURCE_READER}, directory: string, '
                        f'options: {_ARCHIVE_EXTRACT}) => {_ARCHIVE_REPORT}'),
        'configureLimits': f'(limits: {_ARCHIVE_LIMITS}) => Readonly<Required<{_ARCHIVE_LIMITS}>>',
    },
}


def installer_exports():
    for module, functions in INSTALLER_EXPORTS.items():
        for name, declaration in functions.items():
            yield module, name, 'function', declaration
        members = '; '.join(f'{name}: typeof {name}' for name in functions)
        yield module, 'default', 'object', '{ ' + members + ' }'


def crypto_exports(m4):
    if not m4:
        return CRYPTO_EXPORTS
    shape, signature = CRYPTO_EXPORTS['createHash']
    return {'randomBytes': ('function', '(size: number) => QapletBuffer'),
            'randomFillSync': ('function', '<T extends Uint8Array>(buffer: T, offset?: number, size?: number) => T'),
            'default': ('object', '{ createHash: typeof createHash; randomBytes: typeof randomBytes; '
                                  'randomFillSync: typeof randomFillSync }'),
            'createHash': (shape, signature.replace('256`', '${1|256|384|512}`'))}


NETWORK_MODULES = {"node:" + name for name in ("dns", "dns/promises", "net", "tls", "http", "https", "assert", "assert/strict", "zlib", "console", "querystring", "string_decoder")}


def validate(matrix, root=ROOT, *, node_crypto=False, installer=False, m4=False):
    schema_check(matrix, read(root / 'compat/matrix.schema.json'))
    lock = read(root / 'toolchains/node-oracle.lock.json')
    if matrix['oracle'] != {k: lock[k] for k in ('version', 'flags', 'profile')}:
        raise ValueError('Matrix Oracle differs from the fixed lock')
    if matrix['identity']['engine_commit'] != read(root / 'third_party/quickjs/source.lock.json')['commit']:
        raise ValueError('Matrix engine identity differs from the actual engine lock')
    cases = {c['id']: c for c in matrix['cases']}
    if len(cases) != len(matrix['cases']):
        raise ValueError('Duplicate case identity')
    for case in cases.values():
        if not (root / case['source']).is_file():
            raise ValueError('Missing case source: ' + case['source'])
    ids = set()
    for item in matrix['builtins']:
        canonical = item['id']
        if installer and canonical in INSTALLER_EXPORTS:
            if canonical in ids or item['bare'] or not item['registered'] or item['provider'] != 'installer':
                raise ValueError('Invalid installer module identity: ' + canonical)
            ids.add(canonical)
            continue
        if not canonical.startswith('node:') or canonical.startswith('node:node:') or canonical in ids:
            raise ValueError('Duplicate or invalid canonical builtin identity')
        ids.add(canonical)
        if item['registered'] != (item['provider'] != ''):
            raise ValueError('Registered builtin must have an actual provider')
        if m4 and item['provider'] == 'network' and canonical in NETWORK_MODULES:
            continue
        if node_crypto and (item['provider'], canonical) == ('crypto', 'node:crypto'):
            continue
        if item['registered'] and (item['provider'],canonical) not in (('module','node:module'),('events','node:events'),('buffer','node:buffer'),('process','node:process'),('os','node:os'),('path','node:path'),('path','node:path/posix'),('path','node:path/win32'),('url','node:url'),('files','node:fs'),('files','node:fs/promises'),('stream','node:stream'),('stream','node:stream/promises'),('stream','node:tty'),('readline','node:readline'),('readline','node:readline/promises'),('timers','node:timers'),('timers','node:timers/promises'),('performance','node:perf_hooks'),('child_process','node:child_process'),('util','node:util')):
            raise ValueError('No implemented loader for provider: ' + item['provider'])
    from node_abort_types import IMPLEMENTED as abort_implemented
    from node_buffer_types import IMPLEMENTED as buffer_implemented, validate_codec_profiles
    validate_codec_profiles(matrix,root)
    entries, selectors = set(), set()
    implemented = {'builtinModules': ('array', 'readonly string[]'),
                   'isBuiltin': ('function', '(specifier: unknown) => boolean'),
                   'createRequire': ('function', '(filename: string | import("node:url").URL) => QapletCommonJSRequire'),
                   'syncBuiltinESMExports': ('function', '() => void')}
    events_implemented = {
        'EventEmitter': ('function','EventEmitterConstructor'),
        'default': ('function','EventEmitterConstructor'),
        'EventEmitter.prototype.on': ('function','(event: string | symbol, listener: (...args: any[]) => void) => this'),
        'EventEmitter.prototype.emit': ('function','(event: string | symbol, ...args: any[]) => boolean'),
        'EventEmitter.prototype.addListener': ('function','(event: string | symbol, listener: (...args: any[]) => void) => this'),
        'EventEmitter.prototype.once': ('function','(event: string | symbol, listener: (...args: any[]) => void) => this'),
        'EventEmitter.prototype.prependListener': ('function','(event: string | symbol, listener: (...args: any[]) => void) => this'),
        'EventEmitter.prototype.prependOnceListener': ('function','(event: string | symbol, listener: (...args: any[]) => void) => this'),
        'EventEmitter.prototype.off': ('function','(event: string | symbol, listener: (...args: any[]) => void) => this'),
        'EventEmitter.prototype.removeListener': ('function','(event: string | symbol, listener: (...args: any[]) => void) => this'),
        'EventEmitter.prototype.removeAllListeners': ('function','(event?: string | symbol) => this'),
        'EventEmitter.prototype.listeners': ('function','(event: string | symbol) => ((...args: any[]) => void)[]'),
        'EventEmitter.prototype.rawListeners': ('function','(event: string | symbol) => ((...args: any[]) => void)[]'),
        'EventEmitter.prototype.listenerCount': ('function','(event: string | symbol, listener?: (...args: any[]) => void) => number'),
        'EventEmitter.prototype.eventNames': ('function','() => (string | symbol)[]'),
        'EventEmitter.prototype.setMaxListeners': ('function','(maximum: number) => this'),
        'EventEmitter.prototype.getMaxListeners': ('function','() => number'),
    }
    has_events=any(b['id']=='node:events' and b['registered'] for b in matrix['builtins'])
    actual = {('node:module',k):v for k,v in implemented.items()}
    actual.update({('global', path): (shape, declaration) for path, (_, shape, declaration) in CJS_RESOLVE.items()})
    if has_events:actual.update({('node:events',k):v for k,v in events_implemented.items()})
    process_implemented = {name:('number' if name=='pid' else 'object' if name in ('default','versions','release','env') else 'string',
        'Record<string, string | undefined>' if name=='env' else 'Process' if name=='default' else 'number' if name=='pid' else 'Record<string, string>' if name=='versions' else '{name: string}' if name=='release' else 'string')
        for name in ('default','pid','platform','arch','version','versions','release','env')}
    process_implemented.update({'cwd':('function','() => string'),'chdir':('function','(directory: string) => void'),'argv':('array','string[]'),'execPath':('string','string'),'nextTick':('function','(callback: (...args: any[]) => void, ...args: any[]) => void')})
    process_implemented.update({'exit':('function','(code?: number | string | null) => never'),'exitCode':('number','number | undefined')})
    process_implemented.update({
        name: ('object', f'import("node:tty").{terminal} | (import("node:stream").{stream} & {{readonly isTTY?: undefined}})')
        for name, terminal, stream in (('stdin', 'ReadStream', 'Readable'), ('stdout', 'WriteStream', 'Writable'),
                                       ('stderr', 'WriteStream', 'Writable'))})
    os_implemented = {name:('object','OS') if name=='default' else ('string','string') if name=='EOL' else ('function','() => string')
        for name in ('default','platform','arch','type','release','endianness','EOL','homedir','tmpdir')}
    if any(b['id']=='node:process' and b['registered'] for b in matrix['builtins']):actual.update({('node:process',k):v for k,v in process_implemented.items()})
    if any(b['id']=='node:os' and b['registered'] for b in matrix['builtins']):actual.update({('node:os',k):v for k,v in os_implemented.items()})
    if any(b['id']=='node:child_process' and b['registered'] for b in matrix['builtins']):
        actual.update({
            ('node:child_process','ChildProcess'): ('function','new () => ChildProcess'),
            ('node:child_process','spawn'): ('function','((file: string, args?: readonly string[] | SpawnOptions, options?: SpawnOptions) => ChildProcess) & { readonly qapletProcessGroup: true; readonly qapletGroupGrace: (child: ChildProcess, ms: number) => boolean }'),
            ('node:child_process','execFile'): ('function','ExecFile'),
            ('node:child_process','default'): ('object','{ ChildProcess: typeof ChildProcess; spawn: typeof spawn; execFile: typeof execFile }'),
            ('node:child_process','ChildProcess.prototype.kill'): ('function','(signal?: ChildSignal) => boolean'),
        })
    actual.update({('global',key):value for key,value in abort_implemented.items()})
    if any(b['id']=='node:process' and b['registered'] for b in matrix['builtins']):
        actual[('global','process')]=('object','import("node:process").Process')
        actual[('global','global')]=('object','typeof globalThis')
    actual[('global','queueMicrotask')]=('function','(callback: () => void) => void')
    actual[('global', 'Error.captureStackTrace')] = ('function', STACK_CAPTURE_DECLARATION)
    actual.update({('node:perf_hooks','default'):('object','PerfHooks'),('node:perf_hooks','performance'):('object','Performance'),('node:perf_hooks','performance.now'):('function','() => number'),('global','performance'):('object','import("node:perf_hooks").Performance')})
    actual.update(buffer_implemented)
    from node_path_url_types import IMPLEMENTED as path_url_implemented
    actual.update(path_url_implemented)
    from node_files_types import IMPLEMENTED as files_implemented
    actual.update(files_implemented)
    from node_stream_types import IMPLEMENTED as stream_implemented
    actual.update(stream_implemented)
    from node_stream_types import TTY_IMPLEMENTED
    actual.update({('node:tty', key): value for key, value in TTY_IMPLEMENTED.items()})
    from node_readline_types import IMPLEMENTED as readline_implemented
    actual.update(readline_implemented)
    from node_timers_types import IMPLEMENTED as timers_implemented
    actual.update(timers_implemented)
    from node_util_types import IMPLEMENTED as util_implemented
    actual.update(util_implemented)
    if node_crypto:
        actual.update({('node:crypto', k): v for k, v in crypto_exports(m4).items()})
    if installer:
        factories = read(root / 'src/builtins.json')['installer']
        if {spec['id']: spec['namedExports'] for spec in factories} != {
                module: list(functions) for module, functions in INSTALLER_EXPORTS.items()}:
            raise ValueError('Installer factory export drift')
        actual.update({(module, name): (shape, declaration)
                       for module, name, shape, declaration in installer_exports()})
    found = {}
    for entry in matrix['entries']:
        if entry['id'] in entries or entry['module'] not in ids | {'global'}:
            raise ValueError('Duplicate entry or unknown module')
        entries.add(entry['id'])
        selector = (entry['module'], entry['dimension'], entry['path'], tuple(entry['modes']),
                    tuple(entry['profiles']), tuple(entry['platforms']))
        if selector in selectors:
            raise ValueError('Ambiguous duplicate capability selector')
        selectors.add(selector)
        if set(entry['cases']) - cases.keys():
            raise ValueError('Dangling case identity')
        if not entry['profiles'] or not entry['platforms']:
            raise ValueError('Entry must select profile and platform')
        if entry['status'] == 'verified' and (entry['execution'] != 'pass' or not entry['evidence']):
            raise ValueError('Verified capability lacks actual applicable evidence')
        if entry['status'] == 'verified':
            # Passing missing-export/rejection checks prove absence, not support.
            if entry['shape'] == 'absent':
                raise ValueError('Absent capability cannot be verified support')
            if 'all' in entry['platforms']:
                raise ValueError('Verified claims must name actually executed platforms')
            covered = set()
            for evidence in entry['evidence']:
                proof = read(root / evidence)
                if proof.get('status') != 'pass' or controlled_or_probe(proof):
                    raise ValueError('Verified capability requires actual non-probe passing evidence')
                platform = proof.get('target')
                cases_in_proof = {c.get('case_id', c.get('id')) for c in proof.get('cases', ())
                                  if c.get('status') in ('pass', 'match') and not controlled_or_probe(c)}
                if platform not in entry['platforms'] or not set(entry['cases']) <= cases_in_proof:
                    raise ValueError('Capability evidence does not cover its platform/cases')
                covered.add(platform)
            if covered != set(entry['platforms']):
                raise ValueError('Capability evidence leaves a platform unexecuted')
        if entry['callable'] and (entry['status'] == 'unsupported' or entry['shape'] != 'function'):
            raise ValueError('Unsupported or non-function callable declaration')
        if entry['module'] == 'global' and entry['path'] in CJS_RESOLVE:
            dimension, shape, declaration = CJS_RESOLVE[entry['path']]
            if (entry['dimension'], entry['shape'], entry['declaration'], entry['callable']) != (dimension, shape, declaration, shape == 'function'):
                raise ValueError('CommonJS resolver method/option declaration drift: ' + entry['path'])
        setter = 'number | string | undefined | null' if (entry['module'], entry['path']) == ('node:process', 'exitCode') else None
        if entry.get('setter_declaration') != setter:
            raise ValueError('Exit code setter declaration drift: ' + entry['path'])
        if entry['declaration']:
            selector=(entry['module'],entry['path'])
            expected = actual.get(selector)
            if (entry['modes'] != ['node'] or entry['status'] == 'unsupported'
                    or expected != (entry['shape'], entry['declaration']) or selector in found):
                raise ValueError('Declaration has no actual implemented export')
            found[selector] = entry
        elif entry['callable']:
            raise ValueError('Callable has no checked declaration')
        if entry['status'] == 'unsupported' and entry['execution'] == 'pass' and not entry['difference']:
            raise ValueError('Rejection evidence must describe the unsupported behavior')
    if set(found) != set(actual):
        raise ValueError('Provider/declaration export mismatch')
    return matrix


def outputs(matrix, raw):
    matrix_id = hashlib.sha256(raw).hexdigest()
    data = {**matrix, 'matrix_sha256': matrix_id}
    compact = json.dumps(data, ensure_ascii=True, separators=(',', ':'))
    if len(compact.encode('ascii')) > STATIC_CAPABILITIES_LIMIT:
        raise ValueError('Static capability output exceeds the bounded CLI buffer')
    # Keep the embedded blob out of per-instance native/engine allocation.
    lines = ['/* Generated by scripts/capabilities.py; do not edit. */',
             '#ifndef QAPLET_CAPABILITIES_GENERATED_H', '#define QAPLET_CAPABILITIES_GENERATED_H',
             '#define QAPLET_MATRIX_SHA256 ' + json.dumps(matrix_id),
             'static const char qaplet_capabilities_json[] =']
    for i in range(0, len(compact), 100):
        lines.append('  ' + json.dumps(compact[i:i + 100]))
    lines[-1] += ';'
    lines += ['typedef struct { const char *id; int bare, registered; } qaplet_builtin_identity;',
              'static const qaplet_builtin_identity qaplet_builtin_identities[] = {']
    for b in matrix['builtins']:
        # installer_register owns qaplet: host modules. Keep them out of node:module discovery.
        if not b['id'].startswith('node:'):
            continue
        lines.append('  {' + json.dumps(b['id']) + ',' + str(int(b['bare'])) + ',' + str(int(b['registered'])) + '},')
    lines += ['};', '#define QAPLET_BUILTIN_COUNT (sizeof(qaplet_builtin_identities)/sizeof(qaplet_builtin_identities[0]))',
              'typedef enum { QAPLET_BUILTIN_MODULES, QAPLET_IS_BUILTIN, QAPLET_CREATE_REQUIRE, QAPLET_SYNC_BUILTIN_ESM_EXPORTS } qaplet_builtin_export_kind;',
              'typedef struct { const char *name; qaplet_builtin_export_kind kind; } qaplet_builtin_export;',
              'static const qaplet_builtin_export qaplet_module_exports[] = {']
    declarations = ['/// <reference path="./node-timers.d.ts" />','/// <reference path="./node-performance.d.ts" />','/// <reference path="./node-checkpoints.d.ts" />','/// <reference path="./node-buffer.d.ts" />','/// <reference path="./node-path.d.ts" />','/// <reference path="./node-url.d.ts" />','/// <reference path="./node-fs.d.ts" />', '// Generated from compat/matrix.json; only implemented Node-mode exports.',
                    '/// <reference path="./cjs-types.d.ts" />', '// This partial module has no default Module constructor.']
    module_export_kinds = {'builtinModules': 'QAPLET_BUILTIN_MODULES', 'isBuiltin': 'QAPLET_IS_BUILTIN',
                           'createRequire': 'QAPLET_CREATE_REQUIRE',
                           'syncBuiltinESMExports': 'QAPLET_SYNC_BUILTIN_ESM_EXPORTS'}
    for e in matrix['entries']:
        if e['declaration'] and e['module']=='node:module':
            kind = module_export_kinds[e['path']]
            lines.append('  {' + json.dumps(e['path']) + ',' + kind + '},')
    lines += ['};', '#define QAPLET_MODULE_EXPORT_COUNT (sizeof(qaplet_module_exports)/sizeof(qaplet_module_exports[0]))', '#endif', '']
    for alias in ('module', 'node:module'):
        declarations.append('declare module ' + json.dumps(alias) + ' {')
        for e in matrix['entries']:
            if e['declaration'] and e['module']=='node:module':
                declarations.append('  export const ' + e['path'] + ': ' + e['declaration'] + ';')
        declarations.append('}')
    declarations.append('')
    version = ('/* Generated by scripts/capabilities.py; do not edit. */\n'
               '#ifndef QAPLET_VERSION_GENERATED_H\n#define QAPLET_VERSION_GENERATED_H\n'
               '#define QAPLET_CAPABILITIES_JSON_SIZE ' + str(len(compact.encode('ascii'))) + '\n'
               '#define QAPLET_RUNTIME_VERSION ' + json.dumps(matrix['identity']['version']) + '\n#define QAPLET_ENGINE_COMMIT ' + json.dumps(matrix['identity']['engine_commit']) + '\n#endif\n')
    result={'src/capabilities_generated.h': '\n'.join(lines), 'types/node-module.d.ts': '\n'.join(declarations),
            'src/version_generated.h': version}
    if any(b['id']=='node:events' and b['registered'] for b in matrix['builtins']):
        events=['// Generated from compat/matrix.json; only implemented EventEmitter members.']
        for alias in ('events','node:events'):
            events+=['declare module '+json.dumps(alias)+' {','  export interface EventEmitter {']
            for e in matrix['entries']:
                if e['module']=='node:events' and e['declaration'] and e['path'].startswith('EventEmitter.prototype.'):
                    events.append('    '+e['path'].split('.')[-1]+': '+e['declaration']+';')
            events+=['  }','  export interface EventEmitterConstructor {',
                     '    new (options?: {captureRejections?: false}): EventEmitter;','    (this: object, options?: {captureRejections?: false}): void;',
                     '    EventEmitter: EventEmitterConstructor;','    defaultMaxListeners: number;',
                     '  }','  export const EventEmitter: EventEmitterConstructor;',
                     '  const defaultExport: EventEmitterConstructor;','  export default defaultExport;','}']
        result['types/node-events.d.ts']='\n'.join(events)+'\n'
    from node_abort_types import DECLARATIONS as abort_declarations
    result['types/node-abort.d.ts']=abort_declarations
    resolver = {e['path']: e['declaration'] for e in matrix['entries'] if e['module'] == 'global' and e['path'] in CJS_RESOLVE}
    result['types/cjs-types.d.ts'] = '''// Generated from compat/matrix.json; CommonJS module and require types.
// Package resolution and fixed conditions; no ESM bridge or Module constructor.
interface QapletCommonJSModule {
  exports: unknown;
  id?: string;
  filename?: string;
  path?: string;
  loaded?: boolean;
  parent?: QapletCommonJSModule | null;
  children?: QapletCommonJSModule[];
  require?: (specifier: string) => unknown;
}
interface QapletRequireResolveOptions {
  paths?: %(require.resolve.options.paths)s;
}
interface QapletCommonJSRequire {
  (specifier: string): unknown;
  resolve: (%(require.resolve)s) & { paths: %(require.resolve.paths)s };
  cache: Record<string, QapletCommonJSModule | undefined>;
  main: QapletCommonJSModule | undefined;
}
''' % resolver
    result['types/cjs.d.ts'] = '''/// <reference path="./cjs-types.d.ts" />
// Generated from compat/matrix.json; Node-selected CommonJS files.
'''
    if any(e['id'] == 'node-cjs-explicit-files' and e['status'] != 'unsupported' for e in matrix['entries']):
        result['types/cjs.d.ts'] += '''declare var require: QapletCommonJSRequire;
declare var module: QapletCommonJSModule;
declare var exports: unknown;
declare var __filename: string;
declare var __dirname: string;
'''
    if any(e['id']=='12-node-file-formats' and e['status']!='unsupported' for e in matrix['entries']):
        result['types/node-format.d.ts']='''// Generated from compat/matrix.json; Node file ESM metadata.
interface ImportMeta {
  url: string;
  main: boolean;
  filename: string;
  dirname: string;
}
'''
    for module,interface in (('process','Process'),('os','OS')):
        if not any(b['id']=='node:'+module and b['registered'] for b in matrix['builtins']):continue
        entries=[e for e in matrix['entries'] if e['module']=='node:'+module and e['declaration'] and e['path']!='default']
        lines=['// Generated from compat/matrix.json; implemented members only.']
        for alias in (module,'node:'+module):
            lines.append('declare module '+json.dumps(alias)+' {')
            if module=='process':lines.append('  import {EventEmitter} from "node:events";')
            lines.append('  export interface '+interface+(' extends EventEmitter' if module=='process' else '')+' {')
            for e in entries:
                if 'setter_declaration' in e:
                    lines.append('    get '+e['path']+'(): '+e['declaration']+';')
                    lines.append('    set '+e['path']+'(code: '+e['setter_declaration']+');')
                    continue
                lines.append('    '+('readonly ' if e['path'] in ('pid','platform','arch','version','versions','release','stdin','stdout','stderr') and module=='process' or e['path']=='EOL' and module=='os' else '')+e['path']+': '+e['declaration']+';')
            lines.append('  }')
            for e in entries:lines.append('  export const '+e['path']+': '+e['declaration']+';')
            lines+=['  const defaultExport: '+interface+';','  export default defaultExport;','}']
        if module=='process':
            lines.insert(0,'/// <reference path="./node-tty.d.ts" />')
            lines.append('declare var process: import("node:process").Process;')
            lines.append('declare var global: typeof globalThis;')
        result['types/node-'+module+'.d.ts']='\n'.join(lines)+'\n'
    capture = next(e['declaration'] for e in matrix['entries']
                   if (e['module'], e['path']) == ('global', 'Error.captureStackTrace'))
    result['types/node-errors.d.ts'] = (
        '// Generated from compat/matrix.json; implemented Node-mode Error extension.\n'
        'interface ErrorConstructor {\n  captureStackTrace: ' + capture + ';\n}\n')
    child=[entry for entry in matrix['entries'] if entry['module']=='node:child_process' and entry['declaration']]
    if child:
        lines=['// Generated from compat/matrix.json; implemented members only.',
               'declare module "node:child_process" {',
               '  import { Buffer } from "node:buffer";',
               '  import { EventEmitter } from "node:events";',
               '  import { Readable, Writable } from "node:stream";',
               '  export type ChildSignal = "SIGTERM" | "SIGKILL" | 15 | 9;',
               '  export type StdioRoute = "pipe" | "inherit" | "ignore";',
               '  export interface SpawnOptions {',
               '    cwd?: string;',
               '    env?: Record<string, unknown>;',
               '    stdio?: StdioRoute | readonly (StdioRoute | null | undefined)[];',
               '    shell?: false;',
               '    detached?: false;',
               '    qapletProcessGroup?: boolean;',
               '  }',
               '  export type ExecFileEncoding = "buffer" | "utf8" | "utf-8" | "utf16le" | "utf-16le" | "ucs2" | "ucs-2" | "ascii" | "latin1" | "binary" | "hex" | "base64" | "base64url";',
               '  export interface ExecFileOptions<E extends ExecFileEncoding | undefined = ExecFileEncoding | undefined> extends SpawnOptions {',
               '    encoding?: E;',
               '    timeout?: number;',
               '    maxBuffer?: number;',
               '    signal?: AbortSignal;',
               '    killSignal?: ChildSignal;',
               '  }',
               '  export interface ExecFileError extends Error {',
               '    cmd: string;',
               '    code?: string | number | null;',
               '    killed?: boolean;',
               '    signal?: string | null;',
               '    errno?: number;',
               '    syscall?: string;',
               '    path?: string;',
               '    spawnargs?: string[];',
               '    cause?: unknown;',
               '  }',
               '  /** Callback types describe the initial encoding. Calling setEncoding on an output stream can change that side to string. */',
               '  export type ExecFileCallback<T = string> = (error: ExecFileError | null, stdout: T, stderr: T) => void;',
               '  type ExecFileOutput<E> = E extends "buffer" | undefined ? ReturnType<typeof Buffer.from> : string;',
               '  export interface ExecFile {',
               '    (file: string, callback?: ExecFileCallback): ChildProcess;',
               '    (file: string, args: readonly string[], callback?: ExecFileCallback): ChildProcess;',
               '    <E extends ExecFileEncoding | undefined>(file: string, options: ExecFileOptions<E> & { encoding: E }, callback?: ExecFileCallback<ExecFileOutput<E>>): ChildProcess;',
               '    <E extends ExecFileEncoding | undefined>(file: string, args: readonly string[], options: ExecFileOptions<E> & { encoding: E }, callback?: ExecFileCallback<ExecFileOutput<E>>): ChildProcess;',
               '    (file: string, options: ExecFileOptions<never>, callback?: ExecFileCallback): ChildProcess;',
               '    (file: string, args: readonly string[], options: ExecFileOptions<never>, callback?: ExecFileCallback): ChildProcess;',
               '    (file: string, options: ExecFileOptions, callback?: ExecFileCallback<ExecFileOutput<ExecFileEncoding>>): ChildProcess;',
               '    (file: string, args: readonly string[], options: ExecFileOptions, callback?: ExecFileCallback<ExecFileOutput<ExecFileEncoding>>): ChildProcess;',
               '  }',
               '  export interface ChildProcess extends EventEmitter {',
               '    pid: number | undefined;',
               '    killed: boolean;',
               '    exitCode: number | null;',
               '    signalCode: string | null;',
               '    readonly qapletSignalNumber?: number | null;',
               '    readonly qapletGroupCleanup?: "unix-sweep" | "job-empty" | "job-terminated";',
               '    stdin: Writable | null;',
               '    stdout: Readable | null;',
               '    stderr: Readable | null;',
               '    stdio: (Readable | Writable | null)[];',
               '    ref(): this;',
               '    unref(): this;',
               '    kill: '+next(entry['declaration'] for entry in child if entry['path']=='ChildProcess.prototype.kill')+';',
               '  }']
        for entry in child:
            if entry['dimension']!='export':continue
            path=entry['path']
            lines.append('  '+('const defaultExport' if path=='default' else 'export const '+path)+': '+entry['declaration']+';')
        lines+=['  export default defaultExport;', '}',
                'declare module "child_process" { export * from "node:child_process"; export { default } from "node:child_process"; }', '']
        result['types/node-child_process.d.ts']='\n'.join(lines)
    from node_buffer_types import declarations as buffer_declarations
    result['types/node-buffer.d.ts']=buffer_declarations(matrix)
    from node_path_url_types import declarations as path_url_declarations
    result['types/node-path.d.ts']=path_url_declarations(matrix)
    from node_path_url_types import url_declarations
    result['types/node-url.d.ts']=url_declarations()
    from node_files_types import declarations as files_declarations
    result['types/node-fs.d.ts']=files_declarations()
    from node_stream_types import declarations as stream_declarations
    result['types/node-stream.d.ts']=stream_declarations(matrix)
    from node_stream_types import tty_declarations
    result['types/node-tty.d.ts']=tty_declarations(matrix)
    result['types/node-checkpoints.d.ts']='// Generated from compat/matrix.json; Node engine job queue.\ndeclare function queueMicrotask(callback: () => void): void;\n'
    from node_readline_types import declarations as readline_declarations
    result['types/node-readline.d.ts']=readline_declarations(matrix)
    from node_timers_types import declarations as timer_declarations
    result['types/node-timers.d.ts']=timer_declarations(matrix)
    from node_util_types import declarations as util_declarations
    result['types/node-util.d.ts']=util_declarations(matrix)
    performance = {(e['module'], e['path']): e['declaration'] for e in matrix['entries']
                   if e['module'] == 'node:perf_hooks' or (e['module'], e['path']) == ('global', 'performance')}
    perf_module = 'node:perf_hooks'
    perf_builtin = next(item for item in matrix['builtins'] if item['id'] == perf_module)
    bare_alias = ''
    if perf_builtin['bare']:
        bare_alias = 'declare module "perf_hooks" { export * from "node:perf_hooks"; export {default} from "node:perf_hooks"; }\n'
    method_args, method_return = performance[perf_module, 'performance.now'].split(' => ', 1)
    object_type = performance[perf_module, 'performance']
    result['types/node-performance.d.ts']=f'''// Generated from compat/matrix.json; milliseconds since Runtime creation.
declare module "node:perf_hooks" {{
  export interface {object_type} {{ now{method_args}: {method_return}; }}
  export interface {performance[perf_module, 'default']} {{ performance: {object_type}; }}
  export const performance: {object_type};
  const hooks: {performance[perf_module, 'default']};
  export default hooks;
}}
{bare_alias}declare var performance: {performance['global', 'performance']};
'''
    return result


def generate(check=False, root=ROOT):
    from node_buffer_source import generate as buffer_source
    if root==ROOT:buffer_source(check)
    from version import product_version
    source = root / 'compat/matrix.json'
    raw = source.read_bytes()
    matrix = json.loads(raw)
    current = product_version(root)
    if matrix['identity']['version'] != current:
        if check:
            raise ValueError('VERSION differs from compat/matrix.json')
        matrix['identity']['version'] = current
        raw = (json.dumps(matrix, indent=2, ensure_ascii=False) + '\n').encode('utf-8')
    matrix = validate(matrix, root)
    if not check and source.read_bytes() != raw:
        source.write_bytes(raw)
    for name, value in outputs(matrix, raw).items():
        path = root / name
        if check:
            if not path.exists() or path.read_bytes() != value.encode('utf-8'):
                raise ValueError('Generated capability output drift: ' + name)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(value, encoding='utf-8', newline='\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    generate(args.check)
