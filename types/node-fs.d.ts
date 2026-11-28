/// <reference path="./node-buffer.d.ts" />
/// <reference path="./node-url.d.ts" />
// Generated from compat/matrix.json; logical files.
declare module "node:fs" {
  export type PathLike = string | import("node:url").URL;
  export type OpenCallback = (error: Error | null, fd: number) => void;
  export type ReadCallback<T> = (error: Error | null, bytesRead: number, buffer: T) => void;
  export type WriteCallback<T> = (error: Error | null, bytesWritten: number, buffer: T) => void;
  export interface ReadOptions { offset?: number; length?: number; position?: number | bigint | null; }
  export interface WriteOptions { offset?: number; length?: number; position?: number | null; }
  export interface FileOptions { encoding?: string | null; flag?: string | number; mode?: string | number; }
  export interface FS {
    open: { (path: PathLike, callback: OpenCallback): void; (path: PathLike, flags: string | number, callback: OpenCallback): void; (path: PathLike, flags: string | number, mode: string | number, callback: OpenCallback): void; };
    close: (fd: number, callback: (error: Error | null) => void) => void;
    read: { (fd: number, callback: ReadCallback<QapletBuffer>): void; (fd: number, options: ReadOptions, callback: ReadCallback<QapletBuffer>): void; <T extends ArrayBufferView>(fd: number, options: ReadOptions & { buffer: T }, callback: ReadCallback<T>): void; <T extends ArrayBufferView>(fd: number, buffer: T, callback: ReadCallback<T>): void; <T extends ArrayBufferView>(fd: number, buffer: T, options: ReadOptions, callback: ReadCallback<T>): void; <T extends ArrayBufferView>(fd: number, buffer: T, offset: number, length: number, position: number | bigint | null, callback: ReadCallback<T>): void; };
    write: { <T extends ArrayBufferView>(fd: number, data: T, callback: WriteCallback<T>): void; <T extends ArrayBufferView>(fd: number, data: T, options: WriteOptions, callback: WriteCallback<T>): void; <T extends ArrayBufferView>(fd: number, data: T, offset: number, length: number, position: number | null, callback: WriteCallback<T>): void; (fd: number, data: string, callback: WriteCallback<string>): void; (fd: number, data: string, position: number | null, callback: WriteCallback<string>): void; (fd: number, data: string, position: number | null, encoding: string, callback: WriteCallback<string>): void; };
    openSync: (path: PathLike, flags?: string | number, mode?: string | number) => number;
    closeSync: (fd: number) => void;
    readSync: (fd: number, buffer: ArrayBufferView, offsetOrOptions?: number | ReadOptions, length?: number, position?: number | bigint | null) => number;
    writeSync: (fd: number, data: string | ArrayBufferView, offsetOrPositionOrOptions?: number | null | WriteOptions, lengthOrEncoding?: number | string, position?: number | null) => number;
    readFileSync: (path: PathLike | number, options?: string | FileOptions | null) => QapletBuffer | string;
    writeFileSync: (path: PathLike | number, data: string | ArrayBufferView, options?: string | FileOptions | null) => void;
    appendFileSync: (path: PathLike | number, data: string | ArrayBufferView, options?: string | FileOptions | null) => void;
  }
  export const open: { (path: PathLike, callback: OpenCallback): void; (path: PathLike, flags: string | number, callback: OpenCallback): void; (path: PathLike, flags: string | number, mode: string | number, callback: OpenCallback): void; };
  export const close: (fd: number, callback: (error: Error | null) => void) => void;
  export const read: { (fd: number, callback: ReadCallback<QapletBuffer>): void; (fd: number, options: ReadOptions, callback: ReadCallback<QapletBuffer>): void; <T extends ArrayBufferView>(fd: number, options: ReadOptions & { buffer: T }, callback: ReadCallback<T>): void; <T extends ArrayBufferView>(fd: number, buffer: T, callback: ReadCallback<T>): void; <T extends ArrayBufferView>(fd: number, buffer: T, options: ReadOptions, callback: ReadCallback<T>): void; <T extends ArrayBufferView>(fd: number, buffer: T, offset: number, length: number, position: number | bigint | null, callback: ReadCallback<T>): void; };
  export const write: { <T extends ArrayBufferView>(fd: number, data: T, callback: WriteCallback<T>): void; <T extends ArrayBufferView>(fd: number, data: T, options: WriteOptions, callback: WriteCallback<T>): void; <T extends ArrayBufferView>(fd: number, data: T, offset: number, length: number, position: number | null, callback: WriteCallback<T>): void; (fd: number, data: string, callback: WriteCallback<string>): void; (fd: number, data: string, position: number | null, callback: WriteCallback<string>): void; (fd: number, data: string, position: number | null, encoding: string, callback: WriteCallback<string>): void; };
  export const openSync: (path: PathLike, flags?: string | number, mode?: string | number) => number;
  export const closeSync: (fd: number) => void;
  export const readSync: (fd: number, buffer: ArrayBufferView, offsetOrOptions?: number | ReadOptions, length?: number, position?: number | bigint | null) => number;
  export const writeSync: (fd: number, data: string | ArrayBufferView, offsetOrPositionOrOptions?: number | null | WriteOptions, lengthOrEncoding?: number | string, position?: number | null) => number;
  export const readFileSync: (path: PathLike | number, options?: string | FileOptions | null) => QapletBuffer | string;
  export const writeFileSync: (path: PathLike | number, data: string | ArrayBufferView, options?: string | FileOptions | null) => void;
  export const appendFileSync: (path: PathLike | number, data: string | ArrayBufferView, options?: string | FileOptions | null) => void;
  const _default: FS;
  export default _default;
}
declare module "fs" { export * from "node:fs"; export { default } from "node:fs"; }
