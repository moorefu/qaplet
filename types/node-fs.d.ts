/// <reference path="./node-buffer.d.ts" />
/// <reference path="./node-url.d.ts" />
// Generated from compat/matrix.json; logical files.
declare module "node:fs" {
  export type PathLike = string | import("node:url").URL;
  export type OpenCallback = (error: Error | null, fd: number) => void;
  export interface ReadOptions { offset?: number; length?: number; position?: number | bigint | null; }
  export interface WriteOptions { offset?: number; length?: number; position?: number | null; }
  export interface FileOptions { encoding?: string | null; flag?: string | number; mode?: string | number; }
  export interface FS {
    open: { (path: PathLike, callback: OpenCallback): void; (path: PathLike, flags: string | number, callback: OpenCallback): void; (path: PathLike, flags: string | number, mode: string | number, callback: OpenCallback): void; };
    openSync: (path: PathLike, flags?: string | number, mode?: string | number) => number;
    closeSync: (fd: number) => void;
    readSync: (fd: number, buffer: ArrayBufferView, offsetOrOptions?: number | ReadOptions, length?: number, position?: number | bigint | null) => number;
    writeSync: (fd: number, data: string | ArrayBufferView, offsetOrPositionOrOptions?: number | null | WriteOptions, lengthOrEncoding?: number | string, position?: number | null) => number;
    readFileSync: (path: PathLike | number, options?: string | FileOptions | null) => QapletBuffer | string;
    writeFileSync: (path: PathLike | number, data: string | ArrayBufferView, options?: string | FileOptions | null) => void;
    appendFileSync: (path: PathLike | number, data: string | ArrayBufferView, options?: string | FileOptions | null) => void;
  }
  export const open: { (path: PathLike, callback: OpenCallback): void; (path: PathLike, flags: string | number, callback: OpenCallback): void; (path: PathLike, flags: string | number, mode: string | number, callback: OpenCallback): void; };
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
