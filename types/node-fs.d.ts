/// <reference path="./node-abort.d.ts" />
/// <reference path="./node-buffer.d.ts" />
/// <reference path="./node-url.d.ts" />
/// <reference path="./node-stream.d.ts" />
// Generated from compat/matrix.json; logical files.
declare module "node:fs" {
  import type { Readable, ReadableByteChunk, ReadableByteOutput, StreamCallback, Writable } from "node:stream";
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
  export interface FileStreamOptions {
    fd?: number | import("node:fs/promises").FileHandle | null;
    flags?: string | number;
    mode?: string | number;
    autoClose?: boolean;
    emitClose?: boolean;
    highWaterMark?: number;
    start?: number;
    signal?: AbortSignal;
  }
  export interface ReadStreamOptions extends FileStreamOptions {
    encoding?: string | null;
    end?: number;
  }
  export interface WriteStreamOptions extends FileStreamOptions {
    encoding?: string | null;
    flush?: false;
  }
  export interface FileStream {
    readonly fd: number | null; readonly pending: boolean; readonly path?: string;
    readonly flags?: string | number; readonly mode?: string | number; readonly start?: number; readonly autoClose: boolean;
    close(callback?: StreamCallback): void;
  }
  export interface ReadStream<Output = ReadableByteOutput | string> extends Readable<ReadableByteChunk, Output>, FileStream {
    readonly bytesRead: number; readonly end: number;
  }
  export interface WriteStream extends Writable, FileStream { readonly bytesWritten: number; }
  export interface CreateReadStream {
    (path: PathLike | null | undefined, options: string | (ReadStreamOptions & { encoding: string })): ReadStream<string>;
    (path: PathLike | null | undefined, options?: (ReadStreamOptions & { encoding?: null }) | null): ReadStream<ReadableByteOutput>;
    (path: PathLike | null | undefined, options: ReadStreamOptions): ReadStream;
  }
  export type CreateWriteStream = (path: PathLike | null | undefined, options?: string | WriteStreamOptions | null) => WriteStream;
  export interface ReadStreamConstructor extends CreateReadStream {
    new (path: PathLike | null | undefined, options: string | (ReadStreamOptions & { encoding: string })): ReadStream<string>;
    new (path: PathLike | null | undefined, options?: (ReadStreamOptions & { encoding?: null }) | null): ReadStream<ReadableByteOutput>;
    new (path: PathLike | null | undefined, options: ReadStreamOptions): ReadStream;
    readonly prototype: ReadStream;
  }
  export interface WriteStreamConstructor {
    (path: PathLike | null | undefined, options?: string | WriteStreamOptions | null): WriteStream;
    new (path: PathLike | null | undefined, options?: string | WriteStreamOptions | null): WriteStream;
    readonly prototype: WriteStream;
  }
  export interface StatOptions { bigint?: false; throwIfNoEntry?: boolean; }
  export interface StatAsyncOptions { bigint?: false; }
  export type StatCallback = (error: Error | null, stats?: Stats) => void;
  export interface StatAsync {
    (path: PathLike, callback: StatCallback): void;
    (path: PathLike, options: StatAsyncOptions, callback: StatCallback): void;
  }
  export interface MakeDirectoryOptions { mode?: number | string; recursive?: boolean; }
  export type MakeDirectoryCallback = (error: Error | null, path?: string) => void;
  export interface MakeDirectoryAsync {
    (path: PathLike, callback: MakeDirectoryCallback): void;
    (path: PathLike, options: number | string | MakeDirectoryOptions, callback: MakeDirectoryCallback): void;
  }
  export interface MakeDirectorySync {
    (path: PathLike, options?: number | string | (MakeDirectoryOptions & { recursive?: false })): void;
    (path: PathLike, options: MakeDirectoryOptions): string | undefined;
  }
  export interface RemoveOptions { force?: boolean; recursive?: boolean; }
  export interface AsyncRemoveOptions extends RemoveOptions { signal?: AbortSignal; }
  export interface RemoveAsync {
    (path: PathLike, callback: FileCallback): void;
    (path: PathLike, options: AsyncRemoveOptions, callback: FileCallback): void;
  }
  export interface AccessConstants { readonly F_OK: 0; readonly R_OK: 4; readonly W_OK: 2; readonly X_OK: 1; }
  export type ReadDirectoryOptions = { withFileTypes?: boolean } & (
    { recursive?: false; encoding?: string | null } | { recursive?: boolean; encoding?: "utf8" | "utf-8" | null });
  export type DirectoryCallback = (error: Error | null, entries?: (string | QapletBuffer | Dirent)[]) => void;
  export interface ReadDirectoryAsync {
    (path: PathLike, callback: DirectoryCallback): void;
    (path: PathLike, options: string | ReadDirectoryOptions | null, callback: DirectoryCallback): void;
  }
  export interface ReadDirectorySync {
    (path: PathLike, options?: string | (ReadDirectoryOptions & { withFileTypes?: false }) | null): (string | QapletBuffer)[];
    (path: PathLike, options: ReadDirectoryOptions & { withFileTypes: true }): Dirent[];
    (path: PathLike, options: ReadDirectoryOptions): (string | QapletBuffer | Dirent)[];
  }
  export interface RealpathOptions { encoding?: string | null; }
  export type RealpathCallback = (error: Error | null, resolvedPath?: string | QapletBuffer) => void;
  export interface RealpathAsync {
    (path: PathLike, callback: RealpathCallback): void;
    (path: PathLike, options: string | RealpathOptions | null, callback: RealpathCallback): void;
  }
  export interface RealpathSync {
    (path: PathLike): string;
    (path: PathLike, options: "buffer" | { encoding: "buffer" }): QapletBuffer;
    (path: PathLike, options: string | RealpathOptions | null): string | QapletBuffer;
  }
  export interface StatSync {
    (path: PathLike, options?: StatOptions & { throwIfNoEntry?: true }): Stats;
    (path: PathLike, options: StatOptions): Stats | undefined;
  }
  export class Stats {
    dev: number; mode: number; nlink: number; uid: number; gid: number; rdev: number;
    blksize: number; ino: number; size: number; blocks: number;
    atimeMs: number; mtimeMs: number; ctimeMs: number; birthtimeMs: number;
    atime: Date; mtime: Date; ctime: Date; birthtime: Date;
    isFile(): boolean; isDirectory(): boolean; isBlockDevice(): boolean;
    isCharacterDevice(): boolean; isSymbolicLink(): boolean; isFIFO(): boolean; isSocket(): boolean;
  }
  export class Dirent {
    name: string | QapletBuffer; parentPath: string;
    isFile(): boolean; isDirectory(): boolean; isBlockDevice(): boolean;
    isCharacterDevice(): boolean; isSymbolicLink(): boolean; isFIFO(): boolean; isSocket(): boolean;
  }
  export interface FS {
    open: { (path: PathLike, callback: OpenCallback): void; (path: PathLike, flags: string | number, callback: OpenCallback): void; (path: PathLike, flags: string | number, mode: string | number, callback: OpenCallback): void; };
    fsyncSync: (fd: number) => void;
    fsync: (fd: number, callback: (error: Error | null) => void) => void;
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
    statSync: StatSync;
    lstatSync: StatSync;
    stat: StatAsync;
    lstat: StatAsync;
    Stats: typeof Stats;
    mkdirSync: MakeDirectorySync;
    mkdir: MakeDirectoryAsync;
    renameSync: (oldPath: PathLike, newPath: PathLike) => void;
    rename: (oldPath: PathLike, newPath: PathLike, callback: FileCallback) => void;
    unlinkSync: (path: PathLike) => void;
    unlink: (path: PathLike, callback: FileCallback) => void;
    rmSync: (path: PathLike, options?: RemoveOptions) => void;
    rm: RemoveAsync;
    accessSync: (path: PathLike, mode?: number | null) => void;
    access: { (path: PathLike, callback: FileCallback): void; (path: PathLike, mode: number | null, callback: FileCallback): void; };
    existsSync: (path: PathLike) => boolean;
    constants: AccessConstants;
    readdirSync: ReadDirectorySync;
    readdir: ReadDirectoryAsync;
    Dirent: typeof Dirent;
    realpathSync: RealpathSync;
    realpath: RealpathAsync;
    createReadStream: CreateReadStream;
    createWriteStream: CreateWriteStream;
    ReadStream: ReadStreamConstructor;
    WriteStream: WriteStreamConstructor;
    promises: import("node:fs/promises").PromiseFS;
  }
  export const open: { (path: PathLike, callback: OpenCallback): void; (path: PathLike, flags: string | number, callback: OpenCallback): void; (path: PathLike, flags: string | number, mode: string | number, callback: OpenCallback): void; };
  export const fsyncSync: (fd: number) => void;
  export const fsync: (fd: number, callback: (error: Error | null) => void) => void;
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
  export const statSync: StatSync;
  export const lstatSync: StatSync;
  export const stat: StatAsync;
  export const lstat: StatAsync;
  export const mkdirSync: MakeDirectorySync;
  export const mkdir: MakeDirectoryAsync;
  export const renameSync: (oldPath: PathLike, newPath: PathLike) => void;
  export const rename: (oldPath: PathLike, newPath: PathLike, callback: FileCallback) => void;
  export const unlinkSync: (path: PathLike) => void;
  export const unlink: (path: PathLike, callback: FileCallback) => void;
  export const rmSync: (path: PathLike, options?: RemoveOptions) => void;
  export const rm: RemoveAsync;
  export const accessSync: (path: PathLike, mode?: number | null) => void;
  export const access: { (path: PathLike, callback: FileCallback): void; (path: PathLike, mode: number | null, callback: FileCallback): void; };
  export const existsSync: (path: PathLike) => boolean;
  export const constants: AccessConstants;
  export const readdirSync: ReadDirectorySync;
  export const readdir: ReadDirectoryAsync;
  export const realpathSync: RealpathSync;
  export const realpath: RealpathAsync;
  export const createReadStream: CreateReadStream;
  export const createWriteStream: CreateWriteStream;
  export const ReadStream: ReadStreamConstructor;
  export const WriteStream: WriteStreamConstructor;
  export const promises: import("node:fs/promises").PromiseFS;
  const _default: FS;
  export default _default;
}
declare module "fs" { export * from "node:fs"; export { default } from "node:fs"; }
declare module "node:fs/promises" {
  import type { AsyncFileOptions, AsyncRemoveOptions, Dirent, MakeDirectoryOptions, PathLike, ReadDirectoryOptions,
    ReadOptions, ReadStream, ReadStreamOptions, RealpathOptions, StatAsyncOptions, Stats,
    WriteOptions, WriteStream, WriteStreamOptions } from "node:fs";
  import type { ReadableByteOutput } from "node:stream";
  export interface CreateHandleReadStream {
    (options: Omit<ReadStreamOptions, "fd"> & { encoding: string }): ReadStream<string>;
    (options?: (Omit<ReadStreamOptions, "fd"> & { encoding?: null }) | null): ReadStream<ReadableByteOutput>;
    (options: Omit<ReadStreamOptions, "fd">): ReadStream;
  }
  export interface ReadResult<T> { bytesRead: number; buffer: T; }
  export interface WriteResult<T> { bytesWritten: number; buffer: T; }
  export interface FileHandle {
    readonly fd: number;
    read: { (): Promise<ReadResult<QapletBuffer>>; (options: ReadOptions): Promise<ReadResult<QapletBuffer>>; <T extends ArrayBufferView>(options: ReadOptions & { buffer: T }): Promise<ReadResult<T>>; <T extends ArrayBufferView>(buffer: T, options?: ReadOptions): Promise<ReadResult<T>>; <T extends ArrayBufferView>(buffer: T, offset: number, length: number, position: number | bigint | null): Promise<ReadResult<T>>; };
    write: { <T extends ArrayBufferView>(buffer: T, options?: WriteOptions): Promise<WriteResult<T>>; <T extends ArrayBufferView>(buffer: T, offset: number, length: number, position: number | null): Promise<WriteResult<T>>; (data: string, position?: number | null, encoding?: string): Promise<WriteResult<string>>; };
    stat: (options?: { bigint?: false }) => Promise<Stats>;
    sync: () => Promise<void>;
    close: () => Promise<void>;
    createReadStream: CreateHandleReadStream;
    createWriteStream: (options?: Omit<WriteStreamOptions, "fd"> | null) => WriteStream;
  }
  export interface PromiseFS {
    stat: (path: PathLike, options?: StatAsyncOptions) => Promise<Stats>;
    lstat: (path: PathLike, options?: StatAsyncOptions) => Promise<Stats>;
    mkdir: (path: PathLike, options?: number | string | MakeDirectoryOptions) => Promise<string | undefined>;
    rename: (oldPath: PathLike, newPath: PathLike) => Promise<void>;
    unlink: (path: PathLike) => Promise<void>;
    access: (path: PathLike, mode?: number | null) => Promise<void>;
    readdir: (path: PathLike, options?: string | ReadDirectoryOptions | null) => Promise<(string | QapletBuffer | Dirent)[]>;
    realpath: (path: PathLike, options?: string | RealpathOptions | null) => Promise<string | QapletBuffer>;
    rm: (path: PathLike, options?: AsyncRemoveOptions) => Promise<void>;
    open: (path: PathLike, flags?: string | number, mode?: string | number) => Promise<FileHandle>;
    readFile: { (path: PathLike | FileHandle, options: string | (AsyncFileOptions & { encoding: string })): Promise<string>; (path: PathLike | FileHandle, options?: (AsyncFileOptions & { encoding?: null }) | null): Promise<QapletBuffer>; (path: PathLike | FileHandle, options: AsyncFileOptions): Promise<QapletBuffer | string>; };
    writeFile: (path: PathLike | FileHandle, data: string | ArrayBufferView, options?: string | AsyncFileOptions | null) => Promise<void>;
    appendFile: (path: PathLike | FileHandle, data: string | ArrayBufferView, options?: string | AsyncFileOptions | null) => Promise<void>;
  }
  export const stat: (path: PathLike, options?: StatAsyncOptions) => Promise<Stats>;
  export const lstat: (path: PathLike, options?: StatAsyncOptions) => Promise<Stats>;
  export const mkdir: (path: PathLike, options?: number | string | MakeDirectoryOptions) => Promise<string | undefined>;
  export const rename: (oldPath: PathLike, newPath: PathLike) => Promise<void>;
  export const unlink: (path: PathLike) => Promise<void>;
  export const access: (path: PathLike, mode?: number | null) => Promise<void>;
  export const readdir: (path: PathLike, options?: string | ReadDirectoryOptions | null) => Promise<(string | QapletBuffer | Dirent)[]>;
  export const realpath: (path: PathLike, options?: string | RealpathOptions | null) => Promise<string | QapletBuffer>;
  export const rm: (path: PathLike, options?: AsyncRemoveOptions) => Promise<void>;
  export const open: (path: PathLike, flags?: string | number, mode?: string | number) => Promise<FileHandle>;
  export const readFile: { (path: PathLike | FileHandle, options: string | (AsyncFileOptions & { encoding: string })): Promise<string>; (path: PathLike | FileHandle, options?: (AsyncFileOptions & { encoding?: null }) | null): Promise<QapletBuffer>; (path: PathLike | FileHandle, options: AsyncFileOptions): Promise<QapletBuffer | string>; };
  export const writeFile: (path: PathLike | FileHandle, data: string | ArrayBufferView, options?: string | AsyncFileOptions | null) => Promise<void>;
  export const appendFile: (path: PathLike | FileHandle, data: string | ArrayBufferView, options?: string | AsyncFileOptions | null) => Promise<void>;
  const promiseDefault: PromiseFS;
  export default promiseDefault;
}
declare module "fs/promises" { export * from "node:fs/promises"; export { default } from "node:fs/promises"; }
