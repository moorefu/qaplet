// Generated from compat/matrix.json; implemented members only.
declare module "node:child_process" {
  import { EventEmitter } from "node:events";
  import { Readable, Writable } from "node:stream";
  export interface ChildProcess extends EventEmitter {
    pid: number | undefined;
    exitCode: number | null;
    signalCode: string | null;
    stdin: Writable | null;
    stdout: Readable | null;
    stderr: Readable | null;
    stdio: (Readable | Writable | null)[];
    ref(): this;
    unref(): this;
  }
  export const ChildProcess: new () => ChildProcess;
  export const spawn: (file: string, args?: readonly string[]) => ChildProcess;
  const defaultExport: { ChildProcess: typeof ChildProcess; spawn: typeof spawn };
  export default defaultExport;
}
declare module "child_process" { export * from "node:child_process"; export { default } from "node:child_process"; }
