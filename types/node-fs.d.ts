/// <reference path="./node-buffer.d.ts" />
/// <reference path="./node-url.d.ts" />
// Generated from compat/matrix.json.
declare module "node:fs" {
  export type PathLike = string | import("node:url").URL;
  export interface ReadOptions { offset?: number; length?: number; position?: number | bigint | null; }
  export interface WriteOptions { offset?: number; length?: number; position?: number | null; }
  export interface FileOptions { encoding?: string | null; flag?: string | number; mode?: string | number; }
  export interface StatOptions { bigint?: false; throwIfNoEntry?: boolean; }
  export interface MakeDirectoryOptions { mode?: number | string; recursive?: boolean; }
  export interface MakeDirectorySync {
    (path: PathLike, options?: number | string | (MakeDirectoryOptions & { recursive?: false })): void;
    (path: PathLike, options: MakeDirectoryOptions): string | undefined;
  }
  export interface RemoveOptions { force?: boolean; recursive?: boolean; }
  export interface AccessConstants { readonly F_OK: 0; readonly R_OK: 4; readonly W_OK: 2; readonly X_OK: 1; }
  export interface ReadDirectoryOptions { encoding?: string | null; withFileTypes?: boolean; recursive?: false; }
  export interface ReadDirectorySync {
    (path: PathLike, options?: string | (ReadDirectoryOptions & { withFileTypes?: false }) | null): (string | QapletBuffer)[];
    (path: PathLike, options: ReadDirectoryOptions & { withFileTypes: true }): Dirent[];
    (path: PathLike, options: ReadDirectoryOptions): (string | QapletBuffer | Dirent)[];
  }
  export interface RealpathSync {
    (path: PathLike): string;
    (path: PathLike, options: "buffer" | { encoding: "buffer" }): QapletBuffer;
    (path: PathLike, options: string | { encoding?: string | null } | null): string | QapletBuffer;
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
    mkdirSync: MakeDirectorySync;
    renameSync: (oldPath: PathLike, newPath: PathLike) => void;
    unlinkSync: (path: PathLike) => void;
    rmSync: (path: PathLike, options?: RemoveOptions) => void;
    accessSync: (path: PathLike, mode?: number | null) => void;
    existsSync: (path: PathLike) => boolean;
    constants: AccessConstants;
    readdirSync: ReadDirectorySync;
    Dirent: typeof Dirent;
    realpathSync: RealpathSync;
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
  export const mkdirSync: MakeDirectorySync;
  export const renameSync: (oldPath: PathLike, newPath: PathLike) => void;
  export const unlinkSync: (path: PathLike) => void;
  export const rmSync: (path: PathLike, options?: RemoveOptions) => void;
  export const accessSync: (path: PathLike, mode?: number | null) => void;
  export const existsSync: (path: PathLike) => boolean;
  export const constants: AccessConstants;
  export const readdirSync: ReadDirectorySync;
  export const realpathSync: RealpathSync;
  const _default: FS;
  export default _default;
}
declare module "fs" { export * from "node:fs"; export { default } from "node:fs"; }
