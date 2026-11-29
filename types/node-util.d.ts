/// <reference path="./node-stream.d.ts" />
// Generated from compat/matrix.json.
declare module "node:util" {
  export interface StyleTextOptions {
    validateStream?: boolean;
    stream?: import("node:stream").Stream;
  }
  export interface InspectOptions {
    showHidden?: boolean;
    depth?: number | null;
    colors?: boolean;
    customInspect?: boolean;
    maxArrayLength?: number | null;
    maxStringLength?: number | null;
    breakLength?: number;
    compact?: boolean | number;
    sorted?: boolean | ((left: string, right: string) => number);
    getters?: boolean | "get" | "set";
    numericSeparator?: boolean;
  }
  interface InspectProperties {
    readonly custom: unique symbol;
    colors: Record<string, [number, number]>;
    styles: Record<string, string>;
    defaultOptions: InspectOptions;
  }
  interface PromisifyProperties {
    readonly custom: unique symbol;
  }
  export const styleText: (format: string | readonly string[], text: string, options?: StyleTextOptions) => string;
  export const stripVTControlCharacters: (text: string) => string;
  export const format: (...args: unknown[]) => string;
  export const inspect: ((value: unknown, options?: InspectOptions | boolean, depth?: number | null, colors?: boolean) => string) & InspectProperties;
  export const inherits: (constructor: Function, superConstructor: Function) => void;
  export const promisify: (<This, Args extends unknown[], Result>(original: (this: This, ...args: [...Args, (error: any, value: Result) => void]) => unknown) => (this: This, ...args: Args) => Promise<Result>) & PromisifyProperties;
  export const callbackify: <This, Args extends unknown[], Result>(original: (this: This, ...args: Args) => Promise<Result>) => (this: This, ...args: [...Args, (this: This, error: any, value: Result) => void]) => void;
  export interface Util {
    styleText: typeof styleText;
    stripVTControlCharacters: typeof stripVTControlCharacters;
    format: typeof format;
    inspect: typeof inspect;
    inherits: typeof inherits;
    promisify: typeof promisify;
    callbackify: typeof callbackify;
  }
  const util: Util;
  export default util;
}
declare module "util" { export * from "node:util"; export {default} from "node:util"; }
interface QapletConsole {
  log: (...args: unknown[]) => void;
  info: (...args: unknown[]) => void;
  debug: (...args: unknown[]) => void;
  warn: (...args: unknown[]) => void;
  error: (...args: unknown[]) => void;
}
declare var console: QapletConsole;
