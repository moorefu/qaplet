/// <reference path="./node-stream.d.ts" />
// Generated from compat/matrix.json; non-terminal readline.
declare module "node:readline" {
  import {EventEmitter} from "node:events";
  import type {Readable, Writable} from "node:stream";
  export interface InterfaceOptions {
    input: Readable;
    output?: Writable | null;
    terminal?: false;
    crlfDelay?: number;
  }
  export interface Interface extends EventEmitter {
    input: Readable;
    output: Writable | undefined | null;
    terminal: false;
    line: string;
    crlfDelay: number;
    close(): void;
    pause(): this | undefined;
    resume(): this | undefined;
    write(data?: string | Uint8Array): void;
  }
  type CreateInterface = {
    (options: InterfaceOptions): Interface;
    (input: Readable, output?: Writable | null, completer?: undefined, terminal?: false): Interface;
  };
  interface InterfaceConstructor extends CreateInterface {
    new(options: InterfaceOptions): Interface;
    new(input: Readable, output?: Writable | null, completer?: undefined, terminal?: false): Interface;
    readonly prototype: Interface;
  }
  interface ReadlineModule { Interface: InterfaceConstructor; createInterface: CreateInterface; }
  export const Interface: InterfaceConstructor;
  export const createInterface: CreateInterface;
  const readline: ReadlineModule;
  export default readline;
}
declare module "readline" { export * from "node:readline"; export {default} from "node:readline"; }
