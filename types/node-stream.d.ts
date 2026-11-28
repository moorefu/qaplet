/// <reference path="./node-events.d.ts" />
/// <reference path="./node-abort.d.ts" />
// Generated from compat/matrix.json; Stream subset.
declare module "node:stream" {
  import type {EventEmitter} from "node:events";
  export type StreamCallback = (error?: Error | null) => void;
  export interface Stream extends EventEmitter {}
  export type WritableByteChunk = string | ArrayBufferView;
  export type WritableObjectChunk = {} | undefined;
  export interface Writable<Chunk = WritableByteChunk, HookChunk = Chunk> extends Stream {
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
  export interface StreamConstructor {
    new (): Stream;
    Stream: StreamConstructor;
    Writable: WritableConstructor;
    Readable: ReadableConstructor;
  }
  export const Stream: StreamConstructor;
  export const Writable: WritableConstructor;
  export const Readable: ReadableConstructor;
  const stream: StreamConstructor;
  export default stream;
}
declare module "stream" { export * from "node:stream"; export {default} from "node:stream"; }
