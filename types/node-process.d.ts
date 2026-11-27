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
    exit: (code?: number | string | null) => never;
    get exitCode(): number | undefined;
    set exitCode(code: number | undefined | string | null);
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
    exit: (code?: number | string | null) => never;
    get exitCode(): number | undefined;
    set exitCode(code: number | undefined | string | null);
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
  export const exit: (code?: number | string | null) => never;
  export const exitCode: number | undefined;
  const defaultExport: Process;
  export default defaultExport;
}
declare var process: import("node:process").Process;
