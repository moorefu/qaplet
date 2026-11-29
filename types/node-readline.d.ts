/// <reference path="./node-stream.d.ts" />
/// <reference path="./node-abort.d.ts" />
// Generated from compat/matrix.json; non-terminal readline.
declare module "node:readline" {
  import {EventEmitter} from "node:events";
  import type {Readable, Writable} from "node:stream";
  export type QuestionOptions = {signal?: AbortSignal};
  export interface InterfaceOptions {
    input: Readable;
    output?: Writable | null;
    terminal?: false;
    crlfDelay?: number;
    prompt?: string;
    signal?: AbortSignal;
    escapeCodeTimeout?: number;
    tabSize?: number;
    history?: string[];
    historySize?: number;
    removeHistoryDuplicates?: boolean;
    completer?: (...args: any[]) => unknown;
  }
  interface CallbackQuestion {
    (query: string, callback: (answer: string) => void): void;
    (query: string, options: QuestionOptions, callback: (answer: string) => void): void;
  }
  export interface Interface extends EventEmitter {
    input: Readable;
    output: Writable | undefined | null;
    terminal: false;
    line: string;
    cursor?: number;
    closed?: boolean;
    paused?: boolean;
    crlfDelay: number;
    escapeCodeTimeout: number;
    tabSize: number;
    history: string[];
    historySize: number;
    close(): void;
    pause(): this | undefined;
    resume(): this | undefined;
    write(data?: string | Uint8Array): void;
    getPrompt(): string;
    setPrompt(prompt: string): void;
    prompt(): void;
    clearLine(): void;
    question: CallbackQuestion;
  }
  type CreateInterface = {
    (options: InterfaceOptions): Interface;
    (input: Readable, output?: Writable | null, completer?: InterfaceOptions["completer"], terminal?: false): Interface;
  };
  interface InterfaceConstructor extends CreateInterface {
    new(options: InterfaceOptions): Interface;
    new(input: Readable, output?: Writable | null, completer?: InterfaceOptions["completer"], terminal?: false): Interface;
    readonly prototype: Interface;
  }
  export interface ReadlineModule {
    Interface: InterfaceConstructor;
    createInterface: CreateInterface;
    promises: import("node:readline/promises").ReadlineModule;
  }
  export const Interface: InterfaceConstructor;
  export const createInterface: CreateInterface;
  export const promises: import("node:readline/promises").ReadlineModule;
  const readline: ReadlineModule;
  export default readline;
}
declare module "readline" { export * from "node:readline"; export {default} from "node:readline"; }
declare module "node:readline/promises" {
  import {EventEmitter} from "node:events";
  import type {Readable, Writable} from "node:stream";
  export type QuestionOptions = {signal?: AbortSignal};
  import type {InterfaceOptions} from "node:readline";
  export interface Interface extends EventEmitter {
    input: Readable;
    output: Writable | undefined | null;
    terminal: false;
    line: string;
    cursor?: number;
    closed?: boolean;
    paused?: boolean;
    crlfDelay: number;
    escapeCodeTimeout: number;
    tabSize: number;
    history: string[];
    historySize: number;
    close(): void;
    pause(): this | undefined;
    resume(): this | undefined;
    write(data?: string | Uint8Array): void;
    getPrompt(): string;
    setPrompt(prompt: string): void;
    prompt(): void;
    clearLine(): void;
    question: (query: string, options?: QuestionOptions) => Promise<string>;
  }
  type CreateInterface = {
    (options: InterfaceOptions): Interface;
    (input: Readable, output?: Writable | null, completer?: InterfaceOptions["completer"], terminal?: false): Interface;
  };
  interface InterfaceConstructor {
    new(options: InterfaceOptions): Interface;
    new(input: Readable, output?: Writable | null, completer?: InterfaceOptions["completer"], terminal?: false): Interface;
    readonly prototype: Interface;
  }
  export interface ReadlineModule {
    Interface: InterfaceConstructor;
    createInterface: CreateInterface;
  }
  export const Interface: InterfaceConstructor;
  export const createInterface: CreateInterface;
  const readline: ReadlineModule;
  export default readline;
}
declare module "readline/promises" { export * from "node:readline/promises"; export {default} from "node:readline/promises"; }
