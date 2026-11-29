// Generated from compat/matrix.json; implemented members only.
declare module "node:child_process" {
  import { EventEmitter } from "node:events";
  import { Readable, Writable } from "node:stream";
  export type ChildSignal = "SIGTERM" | "SIGKILL" | 15 | 9;
  export type StdioRoute = "pipe" | "inherit" | "ignore";
  export interface SpawnOptions {
    cwd?: string;
    env?: Record<string, unknown>;
    stdio?: StdioRoute | readonly (StdioRoute | null | undefined)[];
    shell?: false;
    detached?: false;
  }
  export interface ChildProcess extends EventEmitter {
    pid: number | undefined;
    killed: boolean;
    exitCode: number | null;
    signalCode: string | null;
    stdin: Writable | null;
    stdout: Readable | null;
    stderr: Readable | null;
    stdio: (Readable | Writable | null)[];
    ref(): this;
    unref(): this;
    kill: (signal?: ChildSignal) => boolean;
  }
  export const ChildProcess: new () => ChildProcess;
  export const spawn: (file: string, args?: readonly string[] | SpawnOptions, options?: SpawnOptions) => ChildProcess;
  const defaultExport: { ChildProcess: typeof ChildProcess; spawn: typeof spawn };
  export default defaultExport;
}
declare module "child_process" { export * from "node:child_process"; export { default } from "node:child_process"; }
