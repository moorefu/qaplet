/// <reference path="./node-buffer.d.ts" />
/// <reference path="./node-url.d.ts" />
// Generated from compat/matrix.json.
declare module "node:fs" {
  export type PathLike = string | import("node:url").URL;
  export interface ReadOptions { offset?: number; length?: number; position?: number | bigint | null; }
  export interface WriteOptions { offset?: number; length?: number; position?: number | null; }
  export interface FileOptions { encoding?: string | null; flag?: string | number; mode?: string | number; }
  export interface StatOptions { bigint?: false; throwIfNoEntry?: boolean; }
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
  export interface FS {
    openSync: (path: PathLike, flags?: string | number, mode?: string | number) => number;
    closeSync: (fd: number) => void;
    readSync: (fd: number, buffer: ArrayBufferView, offsetOrOptions?: number | ReadOptions, length?: number, position?: number | bigint | null) => number;
    writeSync: (fd: number, data: string | ArrayBufferView, offsetOrPositionOrOptions?: number | null | WriteOptions, lengthOrEncoding?: number | string, position?: number | null) => number;
    readFileSync: (path: PathLike | number, options?: string | FileOptions | null) => QapletBuffer | string;
    writeFileSync: (path: PathLike | number, data: string | ArrayBufferView, options?: string | FileOptions | null) => void;
    appendFileSync: (path: PathLike | number, data: string | ArrayBufferView, options?: string | FileOptions | null) => void;
    statSync: StatSync;
    lstatSync: StatSync;
    Stats: typeof Stats;
  }
  export const openSync: (path: PathLike, flags?: string | number, mode?: string | number) => number;
  export const closeSync: (fd: number) => void;
  export const readSync: (fd: number, buffer: ArrayBufferView, offsetOrOptions?: number | ReadOptions, length?: number, position?: number | bigint | null) => number;
  export const writeSync: (fd: number, data: string | ArrayBufferView, offsetOrPositionOrOptions?: number | null | WriteOptions, lengthOrEncoding?: number | string, position?: number | null) => number;
  export const readFileSync: (path: PathLike | number, options?: string | FileOptions | null) => QapletBuffer | string;
  export const writeFileSync: (path: PathLike | number, data: string | ArrayBufferView, options?: string | FileOptions | null) => void;
  export const appendFileSync: (path: PathLike | number, data: string | ArrayBufferView, options?: string | FileOptions | null) => void;
  export const statSync: StatSync;
  export const lstatSync: StatSync;
  const _default: FS;
  export default _default;
}
declare module "fs" { export * from "node:fs"; export { default } from "node:fs"; }
