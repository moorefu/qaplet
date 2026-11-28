/// <reference path="./node-abort.d.ts" />
/// <reference path="./node-buffer.d.ts" />
/// <reference path="./node-url.d.ts" />
// Generated from compat/matrix.json; logical files.
declare module "node:fs" {
  export type PathLike = string | import("node:url").URL;
  export type OpenCallback = (error: Error | null, fd: number) => void;
  export type ReadCallback<T> = (error: Error | null, bytesRead: number, buffer: T) => void;
  export type WriteCallback<T> = (error: Error | null, bytesWritten: number, buffer: T) => void;
  export type ReadFileCallback<T> = (error: Error | null, data: T) => void;
  export type FileCallback = (error: Error | null) => void;
  export interface ReadOptions { offset?: number; length?: number; position?: number | bigint | null; }
  export interface WriteOptions { offset?: number; length?: number; position?: number | null; }
  export interface FileOptions { encoding?: string | null; flag?: string | number; mode?: string | number; }
  export interface AsyncFileOptions extends FileOptions { signal?: AbortSignal; flush?: false; }
  export interface Stats {
    dev: number; mode: number; nlink: number; uid: number; gid: number; rdev: number; blksize: number; ino: number; size: number; blocks: number;
    atimeMs: number; mtimeMs: number; ctimeMs: number; birthtimeMs: number;
    readonly atime: Date; readonly mtime: Date; readonly ctime: Date; readonly birthtime: Date;
    isFile(): boolean; isDirectory(): boolean; isBlockDevice(): boolean; isCharacterDevice(): boolean; isSymbolicLink(): boolean; isFIFO(): boolean; isSocket(): boolean;
  }
  export interface FS {
    open: { (path: PathLike, callback: OpenCallback): void; (path: PathLike, flags: string | number, callback: OpenCallback): void; (path: PathLike, flags: string | number, mode: string | number, callback: OpenCallback): void; };
    close: (fd: number, callback: (error: Error | null) => void) => void;
    read: { (fd: number, callback: ReadCallback<QapletBuffer>): void; (fd: number, options: ReadOptions, callback: ReadCallback<QapletBuffer>): void; <T extends ArrayBufferView>(fd: number, options: ReadOptions & { buffer: T }, callback: ReadCallback<T>): void; <T extends ArrayBufferView>(fd: number, buffer: T, callback: ReadCallback<T>): void; <T extends ArrayBufferView>(fd: number, buffer: T, options: ReadOptions, callback: ReadCallback<T>): void; <T extends ArrayBufferView>(fd: number, buffer: T, offset: number, length: number, position: number | bigint | null, callback: ReadCallback<T>): void; };
    write: { <T extends ArrayBufferView>(fd: number, data: T, callback: WriteCallback<T>): void; <T extends ArrayBufferView>(fd: number, data: T, options: WriteOptions, callback: WriteCallback<T>): void; <T extends ArrayBufferView>(fd: number, data: T, offset: number, length: number, position: number | null, callback: WriteCallback<T>): void; (fd: number, data: string, callback: WriteCallback<string>): void; (fd: number, data: string, position: number | null, callback: WriteCallback<string>): void; (fd: number, data: string, position: number | null, encoding: string, callback: WriteCallback<string>): void; };
    readFile: { (path: PathLike | number, callback: ReadFileCallback<QapletBuffer>): void; (path: PathLike | number, options: string | (AsyncFileOptions & { encoding: string }), callback: ReadFileCallback<string>): void; (path: PathLike | number, options: (AsyncFileOptions & { encoding?: null }) | null, callback: ReadFileCallback<QapletBuffer>): void; (path: PathLike | number, options: AsyncFileOptions, callback: ReadFileCallback<QapletBuffer | string>): void; };
    writeFile: { (path: PathLike | number, data: string | ArrayBufferView, callback: FileCallback): void; (path: PathLike | number, data: string | ArrayBufferView, options: string | AsyncFileOptions | null, callback: FileCallback): void; };
    appendFile: { (path: PathLike | number, data: string | ArrayBufferView, callback: FileCallback): void; (path: PathLike | number, data: string | ArrayBufferView, options: string | AsyncFileOptions | null, callback: FileCallback): void; };
    openSync: (path: PathLike, flags?: string | number, mode?: string | number) => number;
    closeSync: (fd: number) => void;
    readSync: (fd: number, buffer: ArrayBufferView, offsetOrOptions?: number | ReadOptions, length?: number, position?: number | bigint | null) => number;
    writeSync: (fd: number, data: string | ArrayBufferView, offsetOrPositionOrOptions?: number | null | WriteOptions, lengthOrEncoding?: number | string, position?: number | null) => number;
    readFileSync: (path: PathLike | number, options?: string | FileOptions | null) => QapletBuffer | string;
    writeFileSync: (path: PathLike | number, data: string | ArrayBufferView, options?: string | FileOptions | null) => void;
    appendFileSync: (path: PathLike | number, data: string | ArrayBufferView, options?: string | FileOptions | null) => void;
    promises: import("node:fs/promises").PromiseFS;
  }
  export const open: { (path: PathLike, callback: OpenCallback): void; (path: PathLike, flags: string | number, callback: OpenCallback): void; (path: PathLike, flags: string | number, mode: string | number, callback: OpenCallback): void; };
  export const close: (fd: number, callback: (error: Error | null) => void) => void;
  export const read: { (fd: number, callback: ReadCallback<QapletBuffer>): void; (fd: number, options: ReadOptions, callback: ReadCallback<QapletBuffer>): void; <T extends ArrayBufferView>(fd: number, options: ReadOptions & { buffer: T }, callback: ReadCallback<T>): void; <T extends ArrayBufferView>(fd: number, buffer: T, callback: ReadCallback<T>): void; <T extends ArrayBufferView>(fd: number, buffer: T, options: ReadOptions, callback: ReadCallback<T>): void; <T extends ArrayBufferView>(fd: number, buffer: T, offset: number, length: number, position: number | bigint | null, callback: ReadCallback<T>): void; };
  export const write: { <T extends ArrayBufferView>(fd: number, data: T, callback: WriteCallback<T>): void; <T extends ArrayBufferView>(fd: number, data: T, options: WriteOptions, callback: WriteCallback<T>): void; <T extends ArrayBufferView>(fd: number, data: T, offset: number, length: number, position: number | null, callback: WriteCallback<T>): void; (fd: number, data: string, callback: WriteCallback<string>): void; (fd: number, data: string, position: number | null, callback: WriteCallback<string>): void; (fd: number, data: string, position: number | null, encoding: string, callback: WriteCallback<string>): void; };
  export const readFile: { (path: PathLike | number, callback: ReadFileCallback<QapletBuffer>): void; (path: PathLike | number, options: string | (AsyncFileOptions & { encoding: string }), callback: ReadFileCallback<string>): void; (path: PathLike | number, options: (AsyncFileOptions & { encoding?: null }) | null, callback: ReadFileCallback<QapletBuffer>): void; (path: PathLike | number, options: AsyncFileOptions, callback: ReadFileCallback<QapletBuffer | string>): void; };
  export const writeFile: { (path: PathLike | number, data: string | ArrayBufferView, callback: FileCallback): void; (path: PathLike | number, data: string | ArrayBufferView, options: string | AsyncFileOptions | null, callback: FileCallback): void; };
  export const appendFile: { (path: PathLike | number, data: string | ArrayBufferView, callback: FileCallback): void; (path: PathLike | number, data: string | ArrayBufferView, options: string | AsyncFileOptions | null, callback: FileCallback): void; };
  export const openSync: (path: PathLike, flags?: string | number, mode?: string | number) => number;
  export const closeSync: (fd: number) => void;
  export const readSync: (fd: number, buffer: ArrayBufferView, offsetOrOptions?: number | ReadOptions, length?: number, position?: number | bigint | null) => number;
  export const writeSync: (fd: number, data: string | ArrayBufferView, offsetOrPositionOrOptions?: number | null | WriteOptions, lengthOrEncoding?: number | string, position?: number | null) => number;
  export const readFileSync: (path: PathLike | number, options?: string | FileOptions | null) => QapletBuffer | string;
  export const writeFileSync: (path: PathLike | number, data: string | ArrayBufferView, options?: string | FileOptions | null) => void;
  export const appendFileSync: (path: PathLike | number, data: string | ArrayBufferView, options?: string | FileOptions | null) => void;
  export const promises: import("node:fs/promises").PromiseFS;
  const _default: FS;
  export default _default;
}
declare module "fs" { export * from "node:fs"; export { default } from "node:fs"; }
declare module "node:fs/promises" {
  import type { AsyncFileOptions, PathLike, ReadOptions, Stats, WriteOptions } from "node:fs";
  export interface ReadResult<T> { bytesRead: number; buffer: T; }
  export interface WriteResult<T> { bytesWritten: number; buffer: T; }
  export interface FileHandle {
    readonly fd: number;
    read: { (): Promise<ReadResult<QapletBuffer>>; (options: ReadOptions): Promise<ReadResult<QapletBuffer>>; <T extends ArrayBufferView>(options: ReadOptions & { buffer: T }): Promise<ReadResult<T>>; <T extends ArrayBufferView>(buffer: T, options?: ReadOptions): Promise<ReadResult<T>>; <T extends ArrayBufferView>(buffer: T, offset: number, length: number, position: number | bigint | null): Promise<ReadResult<T>>; };
    write: { <T extends ArrayBufferView>(buffer: T, options?: WriteOptions): Promise<WriteResult<T>>; <T extends ArrayBufferView>(buffer: T, offset: number, length: number, position: number | null): Promise<WriteResult<T>>; (data: string, position?: number | null, encoding?: string): Promise<WriteResult<string>>; };
    stat: (options?: { bigint?: false }) => Promise<Stats>;
    close: () => Promise<void>;
  }
  export interface PromiseFS {
    open: (path: PathLike, flags?: string | number, mode?: string | number) => Promise<FileHandle>;
    readFile: { (path: PathLike | FileHandle, options: string | (AsyncFileOptions & { encoding: string })): Promise<string>; (path: PathLike | FileHandle, options?: (AsyncFileOptions & { encoding?: null }) | null): Promise<QapletBuffer>; (path: PathLike | FileHandle, options: AsyncFileOptions): Promise<QapletBuffer | string>; };
    writeFile: (path: PathLike | FileHandle, data: string | ArrayBufferView, options?: string | AsyncFileOptions | null) => Promise<void>;
    appendFile: (path: PathLike | FileHandle, data: string | ArrayBufferView, options?: string | AsyncFileOptions | null) => Promise<void>;
  }
  export const open: (path: PathLike, flags?: string | number, mode?: string | number) => Promise<FileHandle>;
  export const readFile: { (path: PathLike | FileHandle, options: string | (AsyncFileOptions & { encoding: string })): Promise<string>; (path: PathLike | FileHandle, options?: (AsyncFileOptions & { encoding?: null }) | null): Promise<QapletBuffer>; (path: PathLike | FileHandle, options: AsyncFileOptions): Promise<QapletBuffer | string>; };
  export const writeFile: (path: PathLike | FileHandle, data: string | ArrayBufferView, options?: string | AsyncFileOptions | null) => Promise<void>;
  export const appendFile: (path: PathLike | FileHandle, data: string | ArrayBufferView, options?: string | AsyncFileOptions | null) => Promise<void>;
  const promiseDefault: PromiseFS;
  export default promiseDefault;
}
declare module "fs/promises" { export * from "node:fs/promises"; export { default } from "node:fs/promises"; }
