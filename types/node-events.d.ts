// Generated from compat/matrix.json; only implemented EventEmitter members.
declare module "events" {
  export interface EventEmitter {
    on: (event: string | symbol, listener: (...args: any[]) => void) => this;
    emit: (event: string | symbol, ...args: any[]) => boolean;
    addListener: (event: string | symbol, listener: (...args: any[]) => void) => this;
    once: (event: string | symbol, listener: (...args: any[]) => void) => this;
    prependListener: (event: string | symbol, listener: (...args: any[]) => void) => this;
    prependOnceListener: (event: string | symbol, listener: (...args: any[]) => void) => this;
    off: (event: string | symbol, listener: (...args: any[]) => void) => this;
    removeListener: (event: string | symbol, listener: (...args: any[]) => void) => this;
    removeAllListeners: (event?: string | symbol) => this;
    listeners: (event: string | symbol) => ((...args: any[]) => void)[];
    rawListeners: (event: string | symbol) => ((...args: any[]) => void)[];
    listenerCount: (event: string | symbol, listener?: (...args: any[]) => void) => number;
    eventNames: () => (string | symbol)[];
    setMaxListeners: (maximum: number) => this;
    getMaxListeners: () => number;
  }
  export interface EventEmitterConstructor {
    new (options?: {captureRejections?: false}): EventEmitter;
    (this: object, options?: {captureRejections?: false}): void;
    EventEmitter: EventEmitterConstructor;
    defaultMaxListeners: number;
  }
  export const EventEmitter: EventEmitterConstructor;
  const defaultExport: EventEmitterConstructor;
  export default defaultExport;
}
declare module "node:events" {
  export interface EventEmitter {
    on: (event: string | symbol, listener: (...args: any[]) => void) => this;
    emit: (event: string | symbol, ...args: any[]) => boolean;
    addListener: (event: string | symbol, listener: (...args: any[]) => void) => this;
    once: (event: string | symbol, listener: (...args: any[]) => void) => this;
    prependListener: (event: string | symbol, listener: (...args: any[]) => void) => this;
    prependOnceListener: (event: string | symbol, listener: (...args: any[]) => void) => this;
    off: (event: string | symbol, listener: (...args: any[]) => void) => this;
    removeListener: (event: string | symbol, listener: (...args: any[]) => void) => this;
    removeAllListeners: (event?: string | symbol) => this;
    listeners: (event: string | symbol) => ((...args: any[]) => void)[];
    rawListeners: (event: string | symbol) => ((...args: any[]) => void)[];
    listenerCount: (event: string | symbol, listener?: (...args: any[]) => void) => number;
    eventNames: () => (string | symbol)[];
    setMaxListeners: (maximum: number) => this;
    getMaxListeners: () => number;
  }
  export interface EventEmitterConstructor {
    new (options?: {captureRejections?: false}): EventEmitter;
    (this: object, options?: {captureRejections?: false}): void;
    EventEmitter: EventEmitterConstructor;
    defaultMaxListeners: number;
  }
  export const EventEmitter: EventEmitterConstructor;
  const defaultExport: EventEmitterConstructor;
  export default defaultExport;
}
