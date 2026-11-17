// Generated from compat/matrix.json; only implemented EventEmitter members.
declare module "events" {
  export interface EventEmitter {
    on: (event: string | symbol, listener: (...args: any[]) => void) => this;
    emit: (event: string | symbol, ...args: any[]) => boolean;
  }
  export interface EventEmitterConstructor {
    new (): EventEmitter;
    (this: object): void;
    readonly EventEmitter: EventEmitterConstructor;
  }
  export const EventEmitter: EventEmitterConstructor;
  const defaultExport: EventEmitterConstructor;
  export default defaultExport;
}
declare module "node:events" {
  export interface EventEmitter {
    on: (event: string | symbol, listener: (...args: any[]) => void) => this;
    emit: (event: string | symbol, ...args: any[]) => boolean;
  }
  export interface EventEmitterConstructor {
    new (): EventEmitter;
    (this: object): void;
    readonly EventEmitter: EventEmitterConstructor;
  }
  export const EventEmitter: EventEmitterConstructor;
  const defaultExport: EventEmitterConstructor;
  export default defaultExport;
}
