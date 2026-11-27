/// <reference path="./node-abort.d.ts" />
// Generated from compat/matrix.json via scripts/node_timers_types.py.
// Declared subset: no disposal/primitive/close/scheduler or Promise interval.
interface QapletTimeout {
  ref(): this;
  unref(): this;
  hasRef(): boolean;
  refresh(): this;
}
interface QapletImmediate {
  ref(): this;
  unref(): this;
  hasRef(): boolean;
}
interface QapletTimerOptions {
  signal?: AbortSignal;
  ref?: boolean;
}
declare var setTimeout: (callback: (this: QapletTimeout, ...args: any[]) => void, delay?: unknown, ...args: any[]) => QapletTimeout;
declare var setInterval: (callback: (this: QapletTimeout, ...args: any[]) => void, delay?: unknown, ...args: any[]) => QapletTimeout;
declare var setImmediate: (callback: (this: QapletImmediate, ...args: any[]) => void, ...args: any[]) => QapletImmediate;
declare var clearTimeout: (handle?: unknown) => void;
declare var clearInterval: (handle?: unknown) => void;
declare var clearImmediate: (handle?: unknown) => void;
declare module "timers" {
  export type Timeout = QapletTimeout;
  export type Immediate = QapletImmediate;
  export const setTimeout: (callback: (this: QapletTimeout, ...args: any[]) => void, delay?: unknown, ...args: any[]) => QapletTimeout;
  export const setInterval: (callback: (this: QapletTimeout, ...args: any[]) => void, delay?: unknown, ...args: any[]) => QapletTimeout;
  export const setImmediate: (callback: (this: QapletImmediate, ...args: any[]) => void, ...args: any[]) => QapletImmediate;
  export const clearTimeout: (handle?: unknown) => void;
  export const clearInterval: (handle?: unknown) => void;
  export const clearImmediate: (handle?: unknown) => void;
  export interface TimerModule {
    setTimeout: typeof setTimeout;
    setInterval: typeof setInterval;
    setImmediate: typeof setImmediate;
    clearTimeout: typeof clearTimeout;
    clearInterval: typeof clearInterval;
    clearImmediate: typeof clearImmediate;
  }
  const defaultExport: TimerModule;
  export default defaultExport;
}
declare module "node:timers" {
  export type Timeout = QapletTimeout;
  export type Immediate = QapletImmediate;
  export const setTimeout: (callback: (this: QapletTimeout, ...args: any[]) => void, delay?: unknown, ...args: any[]) => QapletTimeout;
  export const setInterval: (callback: (this: QapletTimeout, ...args: any[]) => void, delay?: unknown, ...args: any[]) => QapletTimeout;
  export const setImmediate: (callback: (this: QapletImmediate, ...args: any[]) => void, ...args: any[]) => QapletImmediate;
  export const clearTimeout: (handle?: unknown) => void;
  export const clearInterval: (handle?: unknown) => void;
  export const clearImmediate: (handle?: unknown) => void;
  export interface TimerModule {
    setTimeout: typeof setTimeout;
    setInterval: typeof setInterval;
    setImmediate: typeof setImmediate;
    clearTimeout: typeof clearTimeout;
    clearInterval: typeof clearInterval;
    clearImmediate: typeof clearImmediate;
  }
  const defaultExport: TimerModule;
  export default defaultExport;
}
declare module "timers/promises" {
  export type TimerOptions = QapletTimerOptions;
  export const setTimeout: <T = void>(delay?: number, value?: T, options?: QapletTimerOptions) => Promise<T>;
  export const setImmediate: <T = void>(value?: T, options?: QapletTimerOptions) => Promise<T>;
  export interface PromiseTimerModule {
    setTimeout: typeof setTimeout;
    setImmediate: typeof setImmediate;
  }
  const defaultExport: PromiseTimerModule;
  export default defaultExport;
}
declare module "node:timers/promises" {
  export type TimerOptions = QapletTimerOptions;
  export const setTimeout: <T = void>(delay?: number, value?: T, options?: QapletTimerOptions) => Promise<T>;
  export const setImmediate: <T = void>(value?: T, options?: QapletTimerOptions) => Promise<T>;
  export interface PromiseTimerModule {
    setTimeout: typeof setTimeout;
    setImmediate: typeof setImmediate;
  }
  const defaultExport: PromiseTimerModule;
  export default defaultExport;
}
