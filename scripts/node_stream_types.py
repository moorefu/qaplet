# SPDX-License-Identifier: MIT
"""Declarations for the registered Stream/Writable subset."""
METHODS = {
    'write': '(chunk: Chunk, encoding?: string | StreamCallback, callback?: StreamCallback) => boolean',
    'end': '(chunk?: Chunk | StreamCallback, encoding?: string | StreamCallback, callback?: StreamCallback) => this',
    'destroy': '(error?: Error | null) => this',
    'setDefaultEncoding': '(encoding: string) => this',
    '_write': '(chunk: HookChunk, encoding: string | null | undefined, callback: StreamCallback) => void',
    '_destroy': '(error: Error | null, callback: StreamCallback) => void',
}
PROPERTIES = {
    'writable': 'boolean',
    'writableLength': 'number',
    'writableHighWaterMark': 'number',
    'writableObjectMode': 'boolean',
    'writableNeedDrain': 'boolean',
    'writableEnded': 'boolean',
    'writableFinished': 'boolean',
    'destroyed': 'boolean',
    'closed': 'boolean',
    'errored': 'Error | null',
}
OPTIONS = {
    'objectMode': 'Mode',
    'highWaterMark': 'number',
    'decodeStrings': 'boolean',
    'defaultEncoding': 'string',
    'autoDestroy': 'boolean',
    'emitClose': 'boolean',
    'signal': 'AbortSignal',
    'construct': '(this: Writable<Chunk>, callback: StreamCallback) => void',
    'write': '(this: Writable<Chunk>, chunk: Chunk, encoding: string | null | undefined, callback: StreamCallback) => void',
    'writev': '(this: Writable<Chunk>, chunks: Array<{chunk: Chunk; encoding: string | null | undefined}>, callback: StreamCallback) => void',
    'final': '(this: Writable<Chunk>, callback: StreamCallback) => void',
    'destroy': '(this: Writable<Chunk>, error: Error | null, callback: StreamCallback) => void',
}
EXPORTS = {'default': 'StreamConstructor', 'Stream': 'StreamConstructor', 'Writable': 'WritableConstructor'}
MODULE = 'node:stream'
IMPLEMENTED = {(MODULE, name): ('function', declaration) for name, declaration in EXPORTS.items()}
IMPLEMENTED.update({(MODULE, 'Writable.prototype.' + name): ('function', declaration)
                    for name, declaration in METHODS.items()})
IMPLEMENTED.update({(MODULE, 'Writable.prototype.' + name): ('number' if declaration == 'number' else
                    'boolean' if declaration == 'boolean' else 'object', declaration)
                    for name, declaration in PROPERTIES.items()})
IMPLEMENTED.update({(MODULE, 'WritableOptions.' + name): ('profile', declaration)
                    for name, declaration in OPTIONS.items()})


def declarations(matrix):
    entries = {entry['path']: entry['declaration'] for entry in matrix['entries']
               if entry['module'] == MODULE and entry['declaration']}
    lines = [
        '/// <reference path="./node-events.d.ts" />',
        '/// <reference path="./node-abort.d.ts" />',
        '// Generated from compat/matrix.json; Writable stream subset.',
        'declare module "node:stream" {',
        '  import type {EventEmitter} from "node:events";',
        '  export type StreamCallback = (error?: Error | null) => void;',
        '  export interface Stream extends EventEmitter {}',
        '  export type WritableByteChunk = string | ArrayBufferView;',
        '  export type WritableObjectChunk = {} | undefined;',
        '  export interface Writable<Chunk = WritableByteChunk, HookChunk = Chunk> extends Stream {',
    ]
    for name in METHODS:
        lines.append(f"    {name}: {entries['Writable.prototype.' + name]};")
    for name in PROPERTIES:
        lines.append(f"    readonly {name}: {entries['Writable.prototype.' + name]};")
    lines += ['  }', '  export interface WritableOptions<Chunk = WritableByteChunk, Mode extends boolean = boolean> {']
    for name in OPTIONS:
        lines.append(f"    {name}?: {entries['WritableOptions.' + name]};")
    lines += [
        '  }',
        '  export interface WritableConstructor {',
        '    new <Chunk extends WritableObjectChunk = WritableObjectChunk>(',
        '      options: WritableOptions<Chunk, true> & {objectMode: true}',
        '    ): Writable<Chunk>;',
        '    new <Chunk extends WritableByteChunk = WritableByteChunk>(',
        '      options?: WritableOptions | null',
        '    ): Writable<Chunk, WritableByteChunk>;',
        '    readonly prototype: Writable;',
        '  }',
        '  export interface StreamConstructor {',
        '    new (): Stream;',
        '    Stream: StreamConstructor;',
        '    Writable: WritableConstructor;',
        '  }',
        f"  export const Stream: {entries['Stream']};",
        f"  export const Writable: {entries['Writable']};",
        f"  const stream: {entries['default']};",
        '  export default stream;',
        '}',
        'declare module "stream" { export * from "node:stream"; export {default} from "node:stream"; }',
    ]
    return '\n'.join(lines) + '\n'
