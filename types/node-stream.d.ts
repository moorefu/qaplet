/// <reference path="./node-events.d.ts" />
/// <reference path="./node-abort.d.ts" />
// Generated from compat/matrix.json; Writable stream subset.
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
  export interface StreamConstructor {
    new (): Stream;
    Stream: StreamConstructor;
    Writable: WritableConstructor;
  }
  export const Stream: StreamConstructor;
  export const Writable: WritableConstructor;
  const stream: StreamConstructor;
  export default stream;
}
declare module "stream" { export * from "node:stream"; export {default} from "node:stream"; }
