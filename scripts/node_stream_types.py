# SPDX-License-Identifier: MIT
"""Declarations for the registered Stream subset."""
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
READABLE_METHODS = {
    'push': '(chunk: Input | null, encoding?: string) => boolean',
    'read': '(size?: number) => Output | null',
    'pause': '() => this',
    'resume': '() => this',
    'isPaused': '() => boolean',
    'setEncoding': '(encoding?: string | null) => Readable<Input, string>',
    'destroy': '(error?: Error | null) => this',
    'iterator': '(options?: ReadableIteratorOptions) => ReadableIterator<Input, Output>',
    'Symbol.asyncIterator': '() => ReadableIterator<Input, Output>',
    '_read': '(size: number) => void',
    '_destroy': '(error: Error | null, callback: StreamCallback) => void',
}
READABLE_PROPERTIES = {
    'readable': 'boolean',
    'readableLength': 'number',
    'readableHighWaterMark': 'number',
    'readableObjectMode': 'boolean',
    'readableEncoding': 'string | null',
    'readableFlowing': 'boolean | null',
    'readableEnded': 'boolean',
    'destroyed': 'boolean',
    'closed': 'boolean',
    'errored': 'Error | null',
}
READABLE_OPTIONS = {
    'objectMode': 'Mode',
    'highWaterMark': 'number',
    'encoding': 'Encoding | null',
    'defaultEncoding': 'string',
    'autoDestroy': 'boolean',
    'emitClose': 'boolean',
    'signal': 'AbortSignal',
    'construct': '(this: Readable<Input, Output>, callback: StreamCallback) => void',
    'read': '(this: Readable<Input, Output>, size: number) => void',
    'destroy': '(this: Readable<Input, Output>, error: Error | null, callback: StreamCallback) => void',
}
ITERATOR_OPTIONS = {'destroyOnReturn': 'boolean'}
EXPORTS = {'default': 'StreamConstructor', 'Stream': 'StreamConstructor', 'Writable': 'WritableConstructor',
           'Readable': 'ReadableConstructor'}
MODULE = 'node:stream'
IMPLEMENTED = {(MODULE, name): ('function', declaration) for name, declaration in EXPORTS.items()}
IMPLEMENTED.update({(MODULE, 'Writable.prototype.' + name): ('function', declaration)
                    for name, declaration in METHODS.items()})
IMPLEMENTED.update({(MODULE, 'Writable.prototype.' + name): ('number' if declaration == 'number' else
                    'boolean' if declaration == 'boolean' else 'object', declaration)
                    for name, declaration in PROPERTIES.items()})
IMPLEMENTED.update({(MODULE, 'WritableOptions.' + name): ('profile', declaration)
                    for name, declaration in OPTIONS.items()})
IMPLEMENTED.update({(MODULE, 'Readable.prototype.' + name): ('function', declaration)
                    for name, declaration in READABLE_METHODS.items()})
IMPLEMENTED.update({(MODULE, 'Readable.prototype.' + name): (declaration if declaration in ('number', 'boolean') else
                    'string' if name == 'readableEncoding' else 'boolean' if name == 'readableFlowing' else
                    'object', declaration) for name, declaration in READABLE_PROPERTIES.items()})
IMPLEMENTED.update({(MODULE, 'ReadableOptions.' + name): ('profile', declaration)
                    for name, declaration in READABLE_OPTIONS.items()})
IMPLEMENTED.update({(MODULE, 'ReadableIteratorOptions.' + name): ('profile', declaration)
                    for name, declaration in ITERATOR_OPTIONS.items()})


def declarations(matrix):
    entries = {entry['path']: entry['declaration'] for entry in matrix['entries']
               if entry['module'] == MODULE and entry['declaration']}
    lines = [
        '/// <reference path="./node-events.d.ts" />',
        '/// <reference path="./node-abort.d.ts" />',
        '// Generated from compat/matrix.json; Stream subset.',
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
        '  export type ReadableByteChunk = string | ArrayBufferView | undefined;',
        '  export type ReadableByteOutput = Uint8Array & {toString(encoding?: string, start?: number, end?: number): string};',
        '  export type ReadableObjectChunk = {} | undefined;',
        '  export interface ReadableIterator<Input, Output> extends AsyncIterableIterator<Output> {',
        '    stream: Readable<Input, Output>;',
        '  }',
        '  export interface Readable<Input = ReadableByteChunk, Output = ReadableByteOutput> extends Stream {',
    ]
    for name in READABLE_METHODS:
        member = '[Symbol.asyncIterator]' if name == 'Symbol.asyncIterator' else name
        lines.append(f"    {member}: {entries['Readable.prototype.' + name]};")
    for name in READABLE_PROPERTIES:
        lines.append(f"    readonly {name}: {entries['Readable.prototype.' + name]};")
    lines += ['  }', '  export interface ReadableIteratorOptions {']
    for name in ITERATOR_OPTIONS:
        lines.append(f"    {name}?: {entries['ReadableIteratorOptions.' + name]};")
    lines += [
        '  }',
        '  export interface ReadableOptions<Input = ReadableByteChunk, Output = ReadableByteOutput,',
        '    Mode extends boolean = boolean, Encoding extends string = string> {',
    ]
    for name in READABLE_OPTIONS:
        lines.append(f"    {name}?: {entries['ReadableOptions.' + name]};")
    lines += [
        '  }',
        '  export interface ReadableConstructor {',
        '    new <Chunk extends ReadableObjectChunk = ReadableObjectChunk>(',
        '      options: ReadableOptions<Chunk, Chunk, true, never> & {objectMode: true}',
        '    ): Readable<Chunk, Chunk>;',
        '    new (options: ReadableOptions<ReadableByteChunk, string, false> & {encoding: string}):',
        '      Readable<ReadableByteChunk, string>;',
        '    new (options?: ReadableOptions<ReadableByteChunk, ReadableByteOutput, false, never> | null): Readable;',
        '    <Chunk extends ReadableObjectChunk = ReadableObjectChunk>(',
        '      options: ReadableOptions<Chunk, Chunk, true, never> & {objectMode: true}',
        '    ): Readable<Chunk, Chunk>;',
        '    (options: ReadableOptions<ReadableByteChunk, string, false> & {encoding: string}):',
        '      Readable<ReadableByteChunk, string>;',
        '    (options?: ReadableOptions<ReadableByteChunk, ReadableByteOutput, false, never> | null): Readable;',
        '    readonly prototype: Readable;',
        '  }',
        '  export interface StreamConstructor {',
        '    new (): Stream;',
        '    Stream: StreamConstructor;',
        '    Writable: WritableConstructor;',
        '    Readable: ReadableConstructor;',
        '  }',
        f"  export const Stream: {entries['Stream']};",
        f"  export const Writable: {entries['Writable']};",
        f"  export const Readable: {entries['Readable']};",
        f"  const stream: {entries['default']};",
        '  export default stream;',
        '}',
        'declare module "stream" { export * from "node:stream"; export {default} from "node:stream"; }',
    ]
    return '\n'.join(lines) + '\n'
