// Generated from compat/matrix.json; implemented members only.
declare module "node:child_process" {
  import { Buffer } from "node:buffer";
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
    qapletProcessGroup?: boolean;
  }
  export type ExecFileEncoding = "buffer" | "utf8" | "utf-8" | "utf16le" | "utf-16le" | "ucs2" | "ucs-2" | "ascii" | "latin1" | "binary" | "hex" | "base64" | "base64url";
  export interface ExecFileOptions<E extends ExecFileEncoding | undefined = ExecFileEncoding | undefined> extends SpawnOptions {
    encoding?: E;
    timeout?: number;
    maxBuffer?: number;
    signal?: AbortSignal;
    killSignal?: ChildSignal;
  }
  export interface ExecFileError extends Error {
    cmd: string;
    code?: string | number | null;
    killed?: boolean;
    signal?: string | null;
    errno?: number;
    syscall?: string;
    path?: string;
    spawnargs?: string[];
    cause?: unknown;
  }
  /** Callback types describe the initial encoding. Calling setEncoding on an output stream can change that side to string. */
  export type ExecFileCallback<T = string> = (error: ExecFileError | null, stdout: T, stderr: T) => void;
  type ExecFileOutput<E> = E extends "buffer" | undefined ? ReturnType<typeof Buffer.from> : string;
  export interface ExecFile {
    (file: string, callback?: ExecFileCallback): ChildProcess;
    (file: string, args: readonly string[], callback?: ExecFileCallback): ChildProcess;
    <E extends ExecFileEncoding | undefined>(file: string, options: ExecFileOptions<E> & { encoding: E }, callback?: ExecFileCallback<ExecFileOutput<E>>): ChildProcess;
    <E extends ExecFileEncoding | undefined>(file: string, args: readonly string[], options: ExecFileOptions<E> & { encoding: E }, callback?: ExecFileCallback<ExecFileOutput<E>>): ChildProcess;
    (file: string, options: ExecFileOptions<never>, callback?: ExecFileCallback): ChildProcess;
    (file: string, args: readonly string[], options: ExecFileOptions<never>, callback?: ExecFileCallback): ChildProcess;
    (file: string, options: ExecFileOptions, callback?: ExecFileCallback<ExecFileOutput<ExecFileEncoding>>): ChildProcess;
    (file: string, args: readonly string[], options: ExecFileOptions, callback?: ExecFileCallback<ExecFileOutput<ExecFileEncoding>>): ChildProcess;
  }
  export interface ChildProcess extends EventEmitter {
    pid: number | undefined;
    killed: boolean;
    exitCode: number | null;
    signalCode: string | null;
    readonly qapletSignalNumber?: number | null;
    readonly qapletGroupCleanup?: "unix-sweep" | "job-empty" | "job-terminated";
    stdin: Writable | null;
    stdout: Readable | null;
    stderr: Readable | null;
    stdio: (Readable | Writable | null)[];
    ref(): this;
    unref(): this;
    kill: (signal?: ChildSignal) => boolean;
  }
  export const ChildProcess: new () => ChildProcess;
  export const spawn: ((file: string, args?: readonly string[] | SpawnOptions, options?: SpawnOptions) => ChildProcess) & { readonly qapletProcessGroup: true; readonly qapletGroupGrace: (child: ChildProcess, ms: number) => boolean };
  export const execFile: ExecFile;
  const defaultExport: { ChildProcess: typeof ChildProcess; spawn: typeof spawn; execFile: typeof execFile };
  export default defaultExport;
}
declare module "child_process" { export * from "node:child_process"; export { default } from "node:child_process"; }
