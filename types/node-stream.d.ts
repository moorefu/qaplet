/// <reference path="./node-events.d.ts" />
/// <reference path="./node-abort.d.ts" />
// Generated from compat/matrix.json; Stream subset.
declare module "node:stream" {
  import type {EventEmitter} from "node:events";
  export type StreamCallback = (error?: Error | null) => void;
  export interface Stream extends EventEmitter {
    pipe: <Destination extends EventEmitter & {readonly writable: boolean; write: (...args: any[]) => boolean; end: (...args: any[]) => any}>(destination: Destination, options?: PipeOptions) => Destination;
  }
  export type WritableByteChunk = string | ArrayBufferView;
  export type WritableObjectChunk = {} | undefined;
  export interface Writable<Chunk = WritableByteChunk, HookChunk = Chunk> extends EventEmitter {
    /** Reports ERR_STREAM_CANNOT_PIPE on writable-only streams. */
    pipe: (...args: Parameters<Stream['pipe']>) => void;
    write: (chunk: Chunk, encoding?: string | StreamCallback, callback?: StreamCallback) => boolean;
    end: (chunk?: Chunk | StreamCallback, encoding?: string | StreamCallback, callback?: StreamCallback) => this;
    destroy: (error?: Error | null) => this;
    setDefaultEncoding: (encoding: string) => this;
    _write: (chunk: HookChunk, encoding: string | null | undefined, callback: StreamCallback) => void;
    _destroy: (error: Error | null, callback: StreamCallback) => void;
    readonly writable: boolean;
    readonly writableLength: number;
    readonly writableHighWaterMark: number;
    readonly writableObjectMode: boolean;
    readonly writableNeedDrain: boolean;
    readonly writableEnded: boolean;
    readonly writableFinished: boolean;
    readonly destroyed: boolean;
    readonly closed: boolean;
    readonly errored: Error | null;
  }
  export interface WritableOptions<Chunk = WritableByteChunk, Mode extends boolean = boolean> {
    objectMode?: Mode;
    highWaterMark?: number;
    decodeStrings?: boolean;
    defaultEncoding?: string;
    autoDestroy?: boolean;
    emitClose?: boolean;
    signal?: AbortSignal;
    construct?: (this: Writable<Chunk>, callback: StreamCallback) => void;
    write?: (this: Writable<Chunk>, chunk: Chunk, encoding: string | null | undefined, callback: StreamCallback) => void;
    writev?: (this: Writable<Chunk>, chunks: Array<{chunk: Chunk; encoding: string | null | undefined}>, callback: StreamCallback) => void;
    final?: (this: Writable<Chunk>, callback: StreamCallback) => void;
    destroy?: (this: Writable<Chunk>, error: Error | null, callback: StreamCallback) => void;
  }
  export interface WritableConstructor {
    new <Chunk extends WritableObjectChunk = WritableObjectChunk>(
      options: WritableOptions<Chunk, true> & {objectMode: true}
    ): Writable<Chunk>;
    new <Chunk extends WritableByteChunk = WritableByteChunk>(
      options?: WritableOptions | null
    ): Writable<Chunk, WritableByteChunk>;
    <Chunk extends WritableObjectChunk = WritableObjectChunk>(
      options: WritableOptions<Chunk, true> & {objectMode: true}
    ): Writable<Chunk>;
    <Chunk extends WritableByteChunk = WritableByteChunk>(
      options?: WritableOptions | null
    ): Writable<Chunk, WritableByteChunk>;
    readonly prototype: Writable;
  }
  export type ReadableByteChunk = string | ArrayBufferView | undefined;
  export type ReadableByteOutput = Uint8Array & {toString(encoding?: string, start?: number, end?: number): string};
  export type ReadableObjectChunk = {} | undefined;
  export interface ReadableIterator<Input, Output> extends AsyncIterableIterator<Output> {
    stream: Readable<Input, Output>;
  }
  export interface Readable<Input = ReadableByteChunk, Output = ReadableByteOutput> extends Stream {
    push: (chunk: Input | null, encoding?: string) => boolean;
    read: (size?: number) => Output | null;
    pause: () => this;
    resume: () => this;
    isPaused: () => boolean;
    pipe: <Destination extends EventEmitter & {write: (...args: any[]) => boolean; end: (...args: any[]) => any}>(destination: Destination, options?: PipeOptions) => Destination;
    unpipe: (destination?: EventEmitter) => this;
    setEncoding: (encoding?: string | null) => Readable<Input, string>;
    destroy: (error?: Error | null) => this;
    iterator: (options?: ReadableIteratorOptions) => ReadableIterator<Input, Output>;
    [Symbol.asyncIterator]: () => ReadableIterator<Input, Output>;
    _read: (size: number) => void;
    _destroy: (error: Error | null, callback: StreamCallback) => void;
    readonly readable: boolean;
    readonly readableLength: number;
    readonly readableHighWaterMark: number;
    readonly readableObjectMode: boolean;
    readonly readableEncoding: string | null;
    readonly readableFlowing: boolean | null;
    readonly readableEnded: boolean;
    readonly destroyed: boolean;
    readonly closed: boolean;
    readonly errored: Error | null;
  }
  export interface ReadableIteratorOptions {
    destroyOnReturn?: boolean;
  }
  export interface ReadableOptions<Input = ReadableByteChunk, Output = ReadableByteOutput,
    Mode extends boolean = boolean, Encoding extends string = string> {
    objectMode?: Mode;
    highWaterMark?: number;
    encoding?: Encoding | null;
    defaultEncoding?: string;
    autoDestroy?: boolean;
    emitClose?: boolean;
    signal?: AbortSignal;
    construct?: (this: Readable<Input, Output>, callback: StreamCallback) => void;
    read?: (this: Readable<Input, Output>, size: number) => void;
    destroy?: (this: Readable<Input, Output>, error: Error | null, callback: StreamCallback) => void;
  }
  export interface ReadableConstructor {
    new <Chunk extends ReadableObjectChunk = ReadableObjectChunk>(
      options: ReadableOptions<Chunk, Chunk, true, never> & {objectMode: true}
    ): Readable<Chunk, Chunk>;
    new (options: ReadableOptions<ReadableByteChunk, string, false> & {encoding: string}):
      Readable<ReadableByteChunk, string>;
    new (options?: ReadableOptions<ReadableByteChunk, ReadableByteOutput, false, never> | null): Readable;
    <Chunk extends ReadableObjectChunk = ReadableObjectChunk>(
      options: ReadableOptions<Chunk, Chunk, true, never> & {objectMode: true}
    ): Readable<Chunk, Chunk>;
    (options: ReadableOptions<ReadableByteChunk, string, false> & {encoding: string}):
      Readable<ReadableByteChunk, string>;
    (options?: ReadableOptions<ReadableByteChunk, ReadableByteOutput, false, never> | null): Readable;
    readonly prototype: Readable;
  }
  export interface PipeOptions {
    end?: boolean;
  }
  export interface Duplex<Input = ReadableByteChunk, Output = ReadableByteOutput, Chunk = WritableByteChunk>
    extends Readable<Input, Output>,
    Omit<Writable<Chunk>, keyof Stream | 'destroy' | '_destroy' | 'destroyed' | 'closed' | 'errored'
      | 'end' | 'setDefaultEncoding'> {
    allowHalfOpen: boolean;
    end: (chunk?: Chunk | StreamCallback, encoding?: string | StreamCallback, callback?: StreamCallback) => this;
    setDefaultEncoding: (encoding: string) => this;
    setEncoding: (encoding?: string | null) => Duplex<Input, string, Chunk>;
  }
  export interface DuplexOptions<Input = ReadableByteChunk, Output = ReadableByteOutput, Chunk = WritableByteChunk>
    extends Omit<ReadableOptions<Input, Output>, 'read' | 'construct' | 'destroy'>,
    Omit<WritableOptions<Chunk>, 'construct' | 'write' | 'writev' | 'final' | 'destroy'> {
    readableObjectMode?: boolean;
    writableObjectMode?: boolean;
    readableHighWaterMark?: number;
    writableHighWaterMark?: number;
    allowHalfOpen?: boolean;
    read?: (this: Duplex<Input, Output, Chunk>, size: number) => void;
    construct?: (this: Duplex<Input, Output, Chunk>, callback: StreamCallback) => void;
    write?: (this: Duplex<Input, Output, Chunk>, chunk: Chunk, encoding: string | null | undefined, callback: StreamCallback) => void;
    writev?: (this: Duplex<Input, Output, Chunk>, chunks: Array<{chunk: Chunk; encoding: string | null | undefined}>, callback: StreamCallback) => void;
    final?: (this: Duplex<Input, Output, Chunk>, callback: StreamCallback) => void;
    destroy?: (this: Duplex<Input, Output, Chunk>, error: Error | null, callback: StreamCallback) => void;
  }
  export type TransformCallback<Input> = (error?: Error | null, output?: Input | null) => void;
  export interface Transform<Input = ReadableByteChunk, Output = ReadableByteOutput, Chunk = WritableByteChunk>
    extends Duplex<Input, Output, Chunk> {
    _transform: (chunk: Chunk, encoding: string | null | undefined, callback: TransformCallback<Input>) => void;
  }
  export interface TransformOptions<Input = ReadableByteChunk, Output = ReadableByteOutput, Chunk = WritableByteChunk>
    extends DuplexOptions<Input, Output, Chunk> {
    transform?: (this: Transform<Input, Output, Chunk>, chunk: Chunk, encoding: string | null | undefined, callback: TransformCallback<Input>) => void;
    flush?: (this: Transform<Input, Output, Chunk>, callback: TransformCallback<Input>) => void;
  }
  export interface PassThrough<Input = ReadableByteChunk, Output = ReadableByteOutput, Chunk = WritableByteChunk>
    extends Transform<Input, Output, Chunk> {}
  export interface DuplexConstructor {
    new <Item extends ReadableObjectChunk = ReadableObjectChunk>(
      options: DuplexOptions<Item, Item, Item> & ({objectMode: true} |
        {readableObjectMode: true; writableObjectMode: true})
    ): Duplex<Item, Item, Item>;
    new <Item extends ReadableObjectChunk = ReadableObjectChunk>(
      options: DuplexOptions<Item, Item, WritableByteChunk> & {readableObjectMode: true}
    ): Duplex<Item, Item, WritableByteChunk>;
    new <Item extends WritableObjectChunk = WritableObjectChunk>(
      options: DuplexOptions<ReadableByteChunk, ReadableByteOutput, Item> & {writableObjectMode: true}
    ): Duplex<ReadableByteChunk, ReadableByteOutput, Item>;
    new (options: DuplexOptions<ReadableByteChunk, string, WritableByteChunk> & {encoding: string}):
      Duplex<ReadableByteChunk, string, WritableByteChunk>;
    new <Input = ReadableByteChunk, Output = ReadableByteOutput, Chunk = WritableByteChunk>(
      options?: DuplexOptions<Input, Output, Chunk> | null
    ): Duplex<Input, Output, Chunk>;
    <Item extends ReadableObjectChunk = ReadableObjectChunk>(
      options: DuplexOptions<Item, Item, Item> & ({objectMode: true} |
        {readableObjectMode: true; writableObjectMode: true})
    ): Duplex<Item, Item, Item>;
    <Item extends ReadableObjectChunk = ReadableObjectChunk>(
      options: DuplexOptions<Item, Item, WritableByteChunk> & {readableObjectMode: true}
    ): Duplex<Item, Item, WritableByteChunk>;
    <Item extends WritableObjectChunk = WritableObjectChunk>(
      options: DuplexOptions<ReadableByteChunk, ReadableByteOutput, Item> & {writableObjectMode: true}
    ): Duplex<ReadableByteChunk, ReadableByteOutput, Item>;
    (options: DuplexOptions<ReadableByteChunk, string, WritableByteChunk> & {encoding: string}):
      Duplex<ReadableByteChunk, string, WritableByteChunk>;
    <Input = ReadableByteChunk, Output = ReadableByteOutput, Chunk = WritableByteChunk>(
      options?: DuplexOptions<Input, Output, Chunk> | null
    ): Duplex<Input, Output, Chunk>;
    readonly prototype: Duplex;
  }
  export interface TransformConstructor {
    new <Item extends ReadableObjectChunk = ReadableObjectChunk>(
      options: TransformOptions<Item, Item, Item> & ({objectMode: true} |
        {readableObjectMode: true; writableObjectMode: true})
    ): Transform<Item, Item, Item>;
    new <Item extends ReadableObjectChunk = ReadableObjectChunk>(
      options: TransformOptions<Item, Item, WritableByteChunk> & {readableObjectMode: true}
    ): Transform<Item, Item, WritableByteChunk>;
    new <Item extends WritableObjectChunk = WritableObjectChunk>(
      options: TransformOptions<ReadableByteChunk, ReadableByteOutput, Item> & {writableObjectMode: true}
    ): Transform<ReadableByteChunk, ReadableByteOutput, Item>;
    new (options: TransformOptions<ReadableByteChunk, string, WritableByteChunk> & {encoding: string}):
      Transform<ReadableByteChunk, string, WritableByteChunk>;
    new <Input = ReadableByteChunk, Output = ReadableByteOutput, Chunk = WritableByteChunk>(
      options?: TransformOptions<Input, Output, Chunk> | null
    ): Transform<Input, Output, Chunk>;
    <Item extends ReadableObjectChunk = ReadableObjectChunk>(
      options: TransformOptions<Item, Item, Item> & ({objectMode: true} |
        {readableObjectMode: true; writableObjectMode: true})
    ): Transform<Item, Item, Item>;
    <Item extends ReadableObjectChunk = ReadableObjectChunk>(
      options: TransformOptions<Item, Item, WritableByteChunk> & {readableObjectMode: true}
    ): Transform<Item, Item, WritableByteChunk>;
    <Item extends WritableObjectChunk = WritableObjectChunk>(
      options: TransformOptions<ReadableByteChunk, ReadableByteOutput, Item> & {writableObjectMode: true}
    ): Transform<ReadableByteChunk, ReadableByteOutput, Item>;
    (options: TransformOptions<ReadableByteChunk, string, WritableByteChunk> & {encoding: string}):
      Transform<ReadableByteChunk, string, WritableByteChunk>;
    <Input = ReadableByteChunk, Output = ReadableByteOutput, Chunk = WritableByteChunk>(
      options?: TransformOptions<Input, Output, Chunk> | null
    ): Transform<Input, Output, Chunk>;
    readonly prototype: Transform;
  }
  export interface PassThroughConstructor {
    new <Item extends ReadableObjectChunk = ReadableObjectChunk>(
      options: TransformOptions<Item, Item, Item> & ({objectMode: true} |
        {readableObjectMode: true; writableObjectMode: true})
    ): PassThrough<Item, Item, Item>;
    new <Item extends ReadableObjectChunk = ReadableObjectChunk>(
      options: TransformOptions<Item, Item, WritableByteChunk> & {readableObjectMode: true}
    ): PassThrough<Item, Item, WritableByteChunk>;
    new <Item extends WritableObjectChunk = WritableObjectChunk>(
      options: TransformOptions<ReadableByteChunk, ReadableByteOutput, Item> & {writableObjectMode: true}
    ): PassThrough<ReadableByteChunk, ReadableByteOutput, Item>;
    new (options: TransformOptions<ReadableByteChunk, string, WritableByteChunk> & {encoding: string}):
      PassThrough<ReadableByteChunk, string, WritableByteChunk>;
    new <Input = ReadableByteChunk, Output = ReadableByteOutput, Chunk = WritableByteChunk>(
      options?: TransformOptions<Input, Output, Chunk> | null
    ): PassThrough<Input, Output, Chunk>;
    <Item extends ReadableObjectChunk = ReadableObjectChunk>(
      options: TransformOptions<Item, Item, Item> & ({objectMode: true} |
        {readableObjectMode: true; writableObjectMode: true})
    ): PassThrough<Item, Item, Item>;
    <Item extends ReadableObjectChunk = ReadableObjectChunk>(
      options: TransformOptions<Item, Item, WritableByteChunk> & {readableObjectMode: true}
    ): PassThrough<Item, Item, WritableByteChunk>;
    <Item extends WritableObjectChunk = WritableObjectChunk>(
      options: TransformOptions<ReadableByteChunk, ReadableByteOutput, Item> & {writableObjectMode: true}
    ): PassThrough<ReadableByteChunk, ReadableByteOutput, Item>;
    (options: TransformOptions<ReadableByteChunk, string, WritableByteChunk> & {encoding: string}):
      PassThrough<ReadableByteChunk, string, WritableByteChunk>;
    <Input = ReadableByteChunk, Output = ReadableByteOutput, Chunk = WritableByteChunk>(
      options?: TransformOptions<Input, Output, Chunk> | null
    ): PassThrough<Input, Output, Chunk>;
    readonly prototype: PassThrough;
  }
  export type ReadableSide = Readable<any, any>;
  export type WritableSide = Writable<any, any>;
  export type PipelineStreams<Destination extends WritableSide> =
    [ReadableSide, ...Duplex<any, any, any>[], Destination];
  export interface Pipeline {
    <Destination extends WritableSide>(...streams: [...PipelineStreams<Destination>, StreamCallback]): Destination;
    <Destination extends WritableSide>(streams: Readonly<PipelineStreams<Destination>>, callback: StreamCallback): Destination;
  }
  export interface FinishedOptions {
    readable?: boolean;
    writable?: boolean;
    error?: boolean;
    signal?: AbortSignal;
  }
  export interface Finished {
    (stream: ReadableSide | WritableSide, callback: StreamCallback): () => void;
    (stream: ReadableSide | WritableSide, options: FinishedOptions | null | undefined,
      callback: StreamCallback): () => void;
  }
  export interface StreamConstructor {
    readonly prototype: Stream;
    new (): Stream;
    Stream: StreamConstructor;
    Writable: WritableConstructor;
    Readable: ReadableConstructor;
    Duplex: DuplexConstructor;
    Transform: TransformConstructor;
    PassThrough: PassThroughConstructor;
    pipeline: Pipeline;
    finished: Finished;
    readonly promises: import("node:stream/promises").StreamPromises;
  }
  export const Stream: StreamConstructor;
  export const Writable: WritableConstructor;
  export const Readable: ReadableConstructor;
  export const Duplex: DuplexConstructor;
  export const Transform: TransformConstructor;
  export const PassThrough: PassThroughConstructor;
  export const pipeline: Pipeline;
  export const finished: Finished;
  export const promises: import("node:stream/promises").StreamPromises;
  const stream: StreamConstructor;
  export default stream;
}
declare module "stream" { export * from "node:stream"; export {default} from "node:stream"; }
declare module "node:stream/promises" {
  import type {FinishedOptions, PipelineStreams, ReadableSide, WritableSide} from "node:stream";
  export interface PipelineOptions {
    signal?: AbortSignal;
    end?: boolean;
  }
  export interface PromiseFinishedOptions extends FinishedOptions {
    cleanup?: boolean;
  }
  export interface PromisePipeline {
    <Destination extends WritableSide>(...streams: PipelineStreams<Destination> |
      [...PipelineStreams<Destination>, PipelineOptions]): Promise<void>;
    <Destination extends WritableSide>(streams: Readonly<PipelineStreams<Destination>>,
      options?: PipelineOptions): Promise<void>;
  }
  export type PromiseFinished = (stream: ReadableSide | WritableSide,
    options?: PromiseFinishedOptions | null) => Promise<void>;
  export interface StreamPromises {
    pipeline: PromisePipeline;
    finished: PromiseFinished;
  }
  export const pipeline: PromisePipeline;
  export const finished: PromiseFinished;
  const promises: StreamPromises;
  export default promises;
}
declare module "stream/promises" {
  export * from "node:stream/promises"; export {default} from "node:stream/promises";
}
