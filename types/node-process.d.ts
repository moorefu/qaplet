/// <reference path="./node-tty.d.ts" />
// Generated from compat/matrix.json; implemented members only.
declare module "process" {
  import {EventEmitter} from "node:events";
  export interface Process extends EventEmitter {
    readonly pid: number;
    readonly platform: string;
    readonly arch: string;
    readonly version: string;
    readonly versions: Record<string, string>;
    readonly release: {name: string};
    env: Record<string, string | undefined>;
    cwd: () => string;
    chdir: (directory: string) => void;
    argv: string[];
    execPath: string;
    nextTick: (callback: (...args: any[]) => void, ...args: any[]) => void;
    readonly stdin: import("node:tty").ReadStream | (import("node:stream").Readable & {readonly isTTY?: undefined});
    readonly stdout: import("node:tty").WriteStream | (import("node:stream").Writable & {readonly isTTY?: undefined});
    readonly stderr: import("node:tty").WriteStream | (import("node:stream").Writable & {readonly isTTY?: undefined});
    exit: (code?: number | string | null) => never;
    get exitCode(): number | undefined;
    set exitCode(code: number | string | undefined | null);
  }
  export const pid: number;
  export const platform: string;
  export const arch: string;
  export const version: string;
  export const versions: Record<string, string>;
  export const release: {name: string};
  export const env: Record<string, string | undefined>;
  export const cwd: () => string;
  export const chdir: (directory: string) => void;
  export const argv: string[];
  export const execPath: string;
  export const nextTick: (callback: (...args: any[]) => void, ...args: any[]) => void;
  export const stdin: import("node:tty").ReadStream | (import("node:stream").Readable & {readonly isTTY?: undefined});
  export const stdout: import("node:tty").WriteStream | (import("node:stream").Writable & {readonly isTTY?: undefined});
  export const stderr: import("node:tty").WriteStream | (import("node:stream").Writable & {readonly isTTY?: undefined});
  export const exit: (code?: number | string | null) => never;
  export const exitCode: number | undefined;
  const defaultExport: Process;
  export default defaultExport;
}
declare module "node:process" {
  import {EventEmitter} from "node:events";
  export interface Process extends EventEmitter {
    readonly pid: number;
    readonly platform: string;
    readonly arch: string;
    readonly version: string;
    readonly versions: Record<string, string>;
    readonly release: {name: string};
    env: Record<string, string | undefined>;
    cwd: () => string;
    chdir: (directory: string) => void;
    argv: string[];
    execPath: string;
    nextTick: (callback: (...args: any[]) => void, ...args: any[]) => void;
    readonly stdin: import("node:tty").ReadStream | (import("node:stream").Readable & {readonly isTTY?: undefined});
    readonly stdout: import("node:tty").WriteStream | (import("node:stream").Writable & {readonly isTTY?: undefined});
    readonly stderr: import("node:tty").WriteStream | (import("node:stream").Writable & {readonly isTTY?: undefined});
    exit: (code?: number | string | null) => never;
    get exitCode(): number | undefined;
    set exitCode(code: number | string | undefined | null);
  }
  export const pid: number;
  export const platform: string;
  export const arch: string;
  export const version: string;
  export const versions: Record<string, string>;
  export const release: {name: string};
  export const env: Record<string, string | undefined>;
  export const cwd: () => string;
  export const chdir: (directory: string) => void;
  export const argv: string[];
  export const execPath: string;
  export const nextTick: (callback: (...args: any[]) => void, ...args: any[]) => void;
  export const stdin: import("node:tty").ReadStream | (import("node:stream").Readable & {readonly isTTY?: undefined});
  export const stdout: import("node:tty").WriteStream | (import("node:stream").Writable & {readonly isTTY?: undefined});
  export const stderr: import("node:tty").WriteStream | (import("node:stream").Writable & {readonly isTTY?: undefined});
  export const exit: (code?: number | string | null) => never;
  export const exitCode: number | undefined;
  const defaultExport: Process;
  export default defaultExport;
}
declare var process: import("node:process").Process;
declare var global: typeof globalThis;
