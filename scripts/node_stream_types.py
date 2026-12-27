# SPDX-License-Identifier: MIT
"""Declarations for the registered Stream subset."""
TTY_IMPLEMENTED = {
    'default': ('object', 'TTY'),
    'isatty': ('function', '(fd: number) => boolean'),
    'ReadStream': ('function', 'abstract new (...args: never[]) => ReadStream'),
    'WriteStream': ('function', 'abstract new (...args: never[]) => WriteStream'),
    'ReadStream.prototype.isTTY': ('boolean', 'true'),
    'ReadStream.prototype.isRaw': ('boolean', 'boolean'),
    'ReadStream.prototype.setRawMode': ('function', '(mode: boolean | "raw") => this'),
    'WriteStream.prototype.isTTY': ('boolean', 'true'),
    'WriteStream.prototype.columns': ('number', 'number | undefined'),
    'WriteStream.prototype.rows': ('number', 'number | undefined'),
    'WriteStream.prototype.getWindowSize': ('function', '() => [number | undefined, number | undefined]'),
}


def tty_declarations(matrix):
    entries = {entry['path']: entry['declaration'] for entry in matrix['entries']
               if entry['module'] == 'node:tty' and entry['declaration']}
    lines = ['/// <reference path="./node-stream.d.ts" />',
             '// Generated from compat/matrix.json; attached terminal streams.',
             'declare module "node:tty" {',
             '  import type {Readable, Writable} from "node:stream";']
    for name, parent in (('ReadStream', 'Readable'), ('WriteStream', 'Writable')):
        lines.append(f'  export interface {name} extends {parent} {{')
        prefix = name + '.prototype.'
        for path, declaration in entries.items():
            if path.startswith(prefix):
                member = path[len(prefix):]
                readonly = '' if declaration.startswith('(') else 'readonly '
                lines.append(f'    {readonly}{member}: {declaration};')
        lines.append('  }')
    lines.append('  export interface TTY {')
    for name in ('isatty', 'ReadStream', 'WriteStream'):
        lines.append(f'    {name}: {entries[name]};')
    lines.append('  }')
    for name in ('isatty', 'ReadStream', 'WriteStream'):
        lines.append(f'  export const {name}: {entries[name]};')
    lines += [f"  const tty: {entries['default']};", '  export default tty;', '}',
              'declare module "tty" { export * from "node:tty"; export {default} from "node:tty"; }']
    return '\n'.join(lines) + '\n'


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
    'pipe': '<Destination extends EventEmitter & {write: (...args: any[]) => boolean; end: (...args: any[]) => any}>(destination: Destination, options?: PipeOptions) => Destination',
    'unpipe': '(destination?: EventEmitter) => this',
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
PIPE_OPTIONS = {'end': 'boolean'}
DUPLEX_OPTIONS = {
    'readableObjectMode': 'boolean',
    'writableObjectMode': 'boolean',
    'readableHighWaterMark': 'number',
    'writableHighWaterMark': 'number',
    'allowHalfOpen': 'boolean',
    'read': '(this: Duplex<Input, Output, Chunk>, size: number) => void',
    'construct': '(this: Duplex<Input, Output, Chunk>, callback: StreamCallback) => void',
    'write': '(this: Duplex<Input, Output, Chunk>, chunk: Chunk, encoding: string | null | undefined, callback: StreamCallback) => void',
    'writev': '(this: Duplex<Input, Output, Chunk>, chunks: Array<{chunk: Chunk; encoding: string | null | undefined}>, callback: StreamCallback) => void',
    'final': '(this: Duplex<Input, Output, Chunk>, callback: StreamCallback) => void',
    'destroy': '(this: Duplex<Input, Output, Chunk>, error: Error | null, callback: StreamCallback) => void',
}
TRANSFORM_OPTIONS = {
    'transform': '(this: Transform<Input, Output, Chunk>, chunk: Chunk, encoding: string | null | undefined, callback: TransformCallback<Input>) => void',
    'flush': '(this: Transform<Input, Output, Chunk>, callback: TransformCallback<Input>) => void',
}
TRANSFORM_METHOD = '(chunk: Chunk, encoding: string | null | undefined, callback: TransformCallback<Input>) => void'
EXPORTS = {'default': 'StreamConstructor', 'Stream': 'StreamConstructor', 'Writable': 'WritableConstructor',
           'Readable': 'ReadableConstructor', 'Duplex': 'DuplexConstructor',
           'Transform': 'TransformConstructor', 'PassThrough': 'PassThroughConstructor',
           'pipeline': 'Pipeline', 'finished': 'Finished'}
MODULE = 'node:stream'
PROMISES = 'node:stream/promises'
PROMISES_TYPE = 'import("node:stream/promises").StreamPromises'
FINISHED_OPTIONS = {'readable': 'boolean', 'writable': 'boolean', 'error': 'boolean', 'signal': 'AbortSignal'}
PIPELINE_OPTIONS = {'signal': 'AbortSignal', 'end': 'boolean'}
IMPLEMENTED = {(MODULE, name): ('function', declaration) for name, declaration in EXPORTS.items()}
IMPLEMENTED.update({
    (MODULE, 'promises'): ('object', PROMISES_TYPE),
    (PROMISES, 'default'): ('object', 'StreamPromises'),
    (PROMISES, 'pipeline'): ('function', 'PromisePipeline'),
    (PROMISES, 'finished'): ('function', 'PromiseFinished'),
    (PROMISES, 'PromiseFinishedOptions.cleanup'): ('profile', 'boolean'),
})
for module, name, options in (
    (MODULE, 'FinishedOptions', FINISHED_OPTIONS), (PROMISES, 'PipelineOptions', PIPELINE_OPTIONS),
):
    IMPLEMENTED.update({(module, name + '.' + option): ('profile', declaration)
                        for option, declaration in options.items()})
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
for path, options in (
    ('PipeOptions', PIPE_OPTIONS), ('DuplexOptions', DUPLEX_OPTIONS),
    ('TransformOptions', TRANSFORM_OPTIONS),
):
    IMPLEMENTED.update({(MODULE, path + '.' + name): ('profile', declaration)
                        for name, declaration in options.items()})
IMPLEMENTED.update({
    (MODULE, 'Stream.prototype.pipe'): ('function', '<Destination extends EventEmitter & {readonly writable: boolean; write: (...args: any[]) => boolean; end: (...args: any[]) => any}>(destination: Destination, options?: PipeOptions) => Destination'),
    (MODULE, 'Duplex.prototype.allowHalfOpen'): ('boolean', 'boolean'),
    (MODULE, 'Transform.prototype._transform'): ('function', TRANSFORM_METHOD),
})


def constructor_declarations(name, options):
    lines = [f'  export interface {name}Constructor {{']
    # Both construction forms share the same side-specific modes.
    for call in ('new ', ''):
        lines += [
            f'    {call}<Item extends ReadableObjectChunk = ReadableObjectChunk>(',
            f'      options: {options}<Item, Item, Item> & ({{objectMode: true}} |',
            '        {readableObjectMode: true; writableObjectMode: true})',
            f'    ): {name}<Item, Item, Item>;',
            f'    {call}<Item extends ReadableObjectChunk = ReadableObjectChunk>(',
            f'      options: {options}<Item, Item, WritableByteChunk> & {{readableObjectMode: true}}',
            f'    ): {name}<Item, Item, WritableByteChunk>;',
            f'    {call}<Item extends WritableObjectChunk = WritableObjectChunk>(',
            f'      options: {options}<ReadableByteChunk, ReadableByteOutput, Item> & {{writableObjectMode: true}}',
            f'    ): {name}<ReadableByteChunk, ReadableByteOutput, Item>;',
            f'    {call}(options: {options}<ReadableByteChunk, string, WritableByteChunk> & {{encoding: string}}):',
            f'      {name}<ReadableByteChunk, string, WritableByteChunk>;',
            f'    {call}<Input = ReadableByteChunk, Output = ReadableByteOutput, Chunk = WritableByteChunk>(',
            f'      options?: {options}<Input, Output, Chunk> | null',
            f'    ): {name}<Input, Output, Chunk>;',
        ]
    return [*lines, f'    readonly prototype: {name};', '  }']


def declarations(matrix):
    entries = {entry['path']: entry['declaration'] for entry in matrix['entries']
               if entry['module'] == MODULE and entry['declaration']}
    promises = {entry['path']: entry['declaration'] for entry in matrix['entries']
                if entry['module'] == PROMISES and entry['declaration']}
    lines = [
        '/// <reference path="./node-events.d.ts" />',
        '/// <reference path="./node-abort.d.ts" />',
        '// Generated from compat/matrix.json; Stream subset.',
        'declare module "node:stream" {',
        '  import type {EventEmitter} from "node:events";',
        '  export type StreamCallback = (error?: Error | null) => void;',
        '  export interface Stream extends EventEmitter {',
        f"    pipe: {entries['Stream.prototype.pipe']};",
        '  }',
        '  export type WritableByteChunk = string | ArrayBufferView;',
        '  export type WritableObjectChunk = {} | undefined;',
        '  export interface Writable<Chunk = WritableByteChunk, HookChunk = Chunk> extends EventEmitter {',
        '    /** Reports ERR_STREAM_CANNOT_PIPE on writable-only streams. */',
        "    pipe: (...args: Parameters<Stream['pipe']>) => void;",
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
    ]
    for call in ('new ', ''):
        lines += [
            f'    {call}<Chunk extends WritableObjectChunk = WritableObjectChunk>(',
            '      options: WritableOptions<Chunk, true> & {objectMode: true}',
            '    ): Writable<Chunk>;',
            f'    {call}<Chunk extends WritableByteChunk = WritableByteChunk>(',
            '      options?: WritableOptions | null',
            '    ): Writable<Chunk, WritableByteChunk>;',
        ]
    lines += [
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
        '  export interface PipeOptions {',
        f"    end?: {entries['PipeOptions.end']};",
        '  }',
        '  export interface Duplex<Input = ReadableByteChunk, Output = ReadableByteOutput, Chunk = WritableByteChunk>',
        '    extends Readable<Input, Output>,',
        "    Omit<Writable<Chunk>, keyof Stream | 'destroy' | '_destroy' | 'destroyed' | 'closed' | 'errored'",
        "      | 'end' | 'setDefaultEncoding'> {",
        f"    allowHalfOpen: {entries['Duplex.prototype.allowHalfOpen']};",
        f"    end: {entries['Writable.prototype.end']};",
        f"    setDefaultEncoding: {entries['Writable.prototype.setDefaultEncoding']};",
        f"    setEncoding: {entries['Readable.prototype.setEncoding'].replace('Readable<Input, string>', 'Duplex<Input, string, Chunk>')};",
        '  }',
        '  export interface DuplexOptions<Input = ReadableByteChunk, Output = ReadableByteOutput, Chunk = WritableByteChunk>',
        "    extends Omit<ReadableOptions<Input, Output>, 'read' | 'construct' | 'destroy'>,",
        "    Omit<WritableOptions<Chunk>, 'construct' | 'write' | 'writev' | 'final' | 'destroy'> {",
    ]
    for name in DUPLEX_OPTIONS:
        lines.append(f"    {name}?: {entries['DuplexOptions.' + name]};")
    lines += [
        '  }',
        '  export type TransformCallback<Input> = (error?: Error | null, output?: Input | null) => void;',
        '  export interface Transform<Input = ReadableByteChunk, Output = ReadableByteOutput, Chunk = WritableByteChunk>',
        '    extends Duplex<Input, Output, Chunk> {',
        f"    _transform: {entries['Transform.prototype._transform']};",
        '  }',
        '  export interface TransformOptions<Input = ReadableByteChunk, Output = ReadableByteOutput, Chunk = WritableByteChunk>',
        '    extends DuplexOptions<Input, Output, Chunk> {',
    ]
    for name in TRANSFORM_OPTIONS:
        lines.append(f"    {name}?: {entries['TransformOptions.' + name]};")
    lines += [
        '  }',
        '  export interface PassThrough<Input = ReadableByteChunk, Output = ReadableByteOutput, Chunk = WritableByteChunk>',
        '    extends Transform<Input, Output, Chunk> {}',
    ]
    lines += constructor_declarations('Duplex', 'DuplexOptions')
    lines += constructor_declarations('Transform', 'TransformOptions')
    lines += constructor_declarations('PassThrough', 'TransformOptions')
    lines += [
        '  export type ReadableSide = Readable<any, any>;',
        '  export type WritableSide = Writable<any, any>;',
        '  export type PipelineStreams<Destination extends WritableSide> =',
        '    [ReadableSide, ...Duplex<any, any, any>[], Destination];',
        '  export interface Pipeline {',
        '    <Destination extends WritableSide>(...streams: [...PipelineStreams<Destination>, StreamCallback]): Destination;',
        '    <Destination extends WritableSide>(streams: Readonly<PipelineStreams<Destination>>, callback: StreamCallback): Destination;',
        '  }',
        '  export interface FinishedOptions {',
    ]
    for name in FINISHED_OPTIONS:
        lines.append(f"    {name}?: {entries['FinishedOptions.' + name]};")
    lines += [
        '  }',
        '  export interface Finished {',
        '    (stream: ReadableSide | WritableSide, callback: StreamCallback): () => void;',
        '    (stream: ReadableSide | WritableSide, options: FinishedOptions | null | undefined,',
        '      callback: StreamCallback): () => void;',
        '  }',
        '  export interface StreamConstructor {',
        '    readonly prototype: Stream;',
        '    new (): Stream;',
        '    Stream: StreamConstructor;',
        '    Writable: WritableConstructor;',
        '    Readable: ReadableConstructor;',
        '    Duplex: DuplexConstructor;',
        '    Transform: TransformConstructor;',
        '    PassThrough: PassThroughConstructor;',
        f"    pipeline: {entries['pipeline']};",
        f"    finished: {entries['finished']};",
        f"    readonly promises: {entries['promises']};",
        '  }',
        f"  export const Stream: {entries['Stream']};",
        f"  export const Writable: {entries['Writable']};",
        f"  export const Readable: {entries['Readable']};",
        f"  export const Duplex: {entries['Duplex']};",
        f"  export const Transform: {entries['Transform']};",
        f"  export const PassThrough: {entries['PassThrough']};",
        f"  export const pipeline: {entries['pipeline']};",
        f"  export const finished: {entries['finished']};",
        f"  export const promises: {entries['promises']};",
        f"  const stream: {entries['default']};",
        '  export default stream;',
        '}',
        'declare module "stream" { export * from "node:stream"; export {default} from "node:stream"; }',
        'declare module "node:stream/promises" {',
        '  import type {FinishedOptions, PipelineStreams, ReadableSide, WritableSide} from "node:stream";',
        '  export interface PipelineOptions {',
    ]
    for name in PIPELINE_OPTIONS:
        lines.append(f"    {name}?: {promises['PipelineOptions.' + name]};")
    lines += [
        '  }',
        '  export interface PromiseFinishedOptions extends FinishedOptions {',
        f"    cleanup?: {promises['PromiseFinishedOptions.cleanup']};",
        '  }',
        '  export interface PromisePipeline {',
        '    <Destination extends WritableSide>(...streams: PipelineStreams<Destination> |',
        '      [...PipelineStreams<Destination>, PipelineOptions]): Promise<void>;',
        '    <Destination extends WritableSide>(streams: Readonly<PipelineStreams<Destination>>,',
        '      options?: PipelineOptions): Promise<void>;',
        '  }',
        '  export type PromiseFinished = (stream: ReadableSide | WritableSide,',
        '    options?: PromiseFinishedOptions | null) => Promise<void>;',
        '  export interface StreamPromises {',
        f"    pipeline: {promises['pipeline']};",
        f"    finished: {promises['finished']};",
        '  }',
        f"  export const pipeline: {promises['pipeline']};",
        f"  export const finished: {promises['finished']};",
        f"  const promises: {promises['default']};",
        '  export default promises;',
        '}',
        'declare module "stream/promises" {',
        '  export * from "node:stream/promises"; export {default} from "node:stream/promises";',
        '}',
    ]
    return '\n'.join(lines) + '\n'
