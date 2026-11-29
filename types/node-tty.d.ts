/// <reference path="./node-stream.d.ts" />
// Generated from compat/matrix.json; attached terminal streams.
declare module "node:tty" {
  import type {Readable, Writable} from "node:stream";
  export interface ReadStream extends Readable {
    readonly isTTY: true;
    readonly isRaw: boolean;
    setRawMode: (mode: boolean | "raw") => this;
  }
  export interface WriteStream extends Writable {
    readonly isTTY: true;
    readonly columns: number | undefined;
    readonly rows: number | undefined;
    getWindowSize: () => [number | undefined, number | undefined];
  }
  export interface TTY {
    isatty: (fd: number) => boolean;
    ReadStream: abstract new (...args: never[]) => ReadStream;
    WriteStream: abstract new (...args: never[]) => WriteStream;
  }
  export const isatty: (fd: number) => boolean;
  export const ReadStream: abstract new (...args: never[]) => ReadStream;
  export const WriteStream: abstract new (...args: never[]) => WriteStream;
  const tty: TTY;
  export default tty;
}
declare module "tty" { export * from "node:tty"; export {default} from "node:tty"; }
