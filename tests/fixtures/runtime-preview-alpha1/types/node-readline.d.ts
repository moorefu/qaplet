/// <reference path="./node-stream.d.ts" />
/// <reference path="./node-abort.d.ts" />
// Generated from compat/matrix.json.
declare module "node:readline" {
  import {EventEmitter} from "node:events";
  import type {Readable, Writable} from "node:stream";
  export type QuestionOptions = {signal?: AbortSignal};
  export interface Key {
    sequence?: string;
    name?: string;
    ctrl?: boolean;
    meta?: boolean;
    shift?: boolean;
    code?: string;
  }
  type OutputCallback = (error?: Error | null) => void;
  interface CommonOptions {
    input: Readable;
    output?: Writable | null;
    crlfDelay?: number;
    prompt?: string;
    signal?: AbortSignal;
    escapeCodeTimeout?: number;
    tabSize?: number;
    history?: string[];
    historySize?: number;
    removeHistoryDuplicates?: boolean;
  }
  type Completer = (...args: any[]) => unknown;
  export type InterfaceOptions = CommonOptions & (
    {terminal?: boolean; completer?: undefined} |
    {terminal?: false; completer: Completer}
  );
  interface CallbackQuestion {
    (query: string, callback: (answer: string) => void): void;
    (query: string, options: QuestionOptions, callback: (answer: string) => void): void;
  }
  export interface Interface extends EventEmitter {
    input: Readable;
    output: Writable | undefined | null;
    terminal: boolean;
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
    write(data?: string | Uint8Array | null, key?: Key): void;
    getPrompt(): string;
    setPrompt(prompt: string): void;
    prompt(preserveCursor?: boolean): void;
    clearLine(): void;
    question: CallbackQuestion;
  }
  type CreateInterface = {
    (options: InterfaceOptions): Interface;
    (input: Readable, output?: Writable | null, completer?: undefined, terminal?: boolean): Interface;
    (input: Readable, output: Writable | null | undefined, completer: InterfaceOptions["completer"], terminal?: false): Interface;
  };
  interface InterfaceConstructor extends CreateInterface {
    new(options: InterfaceOptions): Interface;
    new(input: Readable, output?: Writable | null, completer?: undefined, terminal?: boolean): Interface;
    new(input: Readable, output: Writable | null | undefined, completer: InterfaceOptions["completer"], terminal?: false): Interface;
    readonly prototype: Interface;
  }
  export interface ReadlineModule {
    Interface: InterfaceConstructor;
    createInterface: CreateInterface;
    promises: import("node:readline/promises").ReadlineModule;
    emitKeypressEvents: (input: Readable, options?: {escapeCodeTimeout?: number}) => void;
    moveCursor: (stream: Writable | null | undefined, dx: number, dy: number, callback?: OutputCallback) => boolean;
    clearLine: (stream: Writable | null | undefined, direction: -1 | 0 | 1, callback?: OutputCallback) => boolean;
  }
  export const Interface: InterfaceConstructor;
  export const createInterface: CreateInterface;
  export const promises: import("node:readline/promises").ReadlineModule;
  export const emitKeypressEvents: (input: Readable, options?: {escapeCodeTimeout?: number}) => void;
  export const moveCursor: (stream: Writable | null | undefined, dx: number, dy: number, callback?: OutputCallback) => boolean;
  export const clearLine: (stream: Writable | null | undefined, direction: -1 | 0 | 1, callback?: OutputCallback) => boolean;
  const readline: ReadlineModule;
  export default readline;
}
declare module "readline" { export * from "node:readline"; export {default} from "node:readline"; }
declare module "node:readline/promises" {
  import {EventEmitter} from "node:events";
  import type {Readable, Writable} from "node:stream";
  export type QuestionOptions = {signal?: AbortSignal};
  import type {InterfaceOptions, Key} from "node:readline";
  export interface Interface extends EventEmitter {
    input: Readable;
    output: Writable | undefined | null;
    terminal: boolean;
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
    write(data?: string | Uint8Array | null, key?: Key): void;
    getPrompt(): string;
    setPrompt(prompt: string): void;
    prompt(preserveCursor?: boolean): void;
    clearLine(): void;
    question: (query: string, options?: QuestionOptions) => Promise<string>;
  }
  type CreateInterface = {
    (options: InterfaceOptions): Interface;
    (input: Readable, output?: Writable | null, completer?: undefined, terminal?: boolean): Interface;
    (input: Readable, output: Writable | null | undefined, completer: InterfaceOptions["completer"], terminal?: false): Interface;
  };
  interface InterfaceConstructor {
    new(options: InterfaceOptions): Interface;
    new(input: Readable, output?: Writable | null, completer?: undefined, terminal?: boolean): Interface;
    new(input: Readable, output: Writable | null | undefined, completer: InterfaceOptions["completer"], terminal?: false): Interface;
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
