import { readA } from './cycle-b.mjs';
globalThis.interopTrace.push('a');
globalThis.interopReentry();
export const value = 42;
export function read() { return readA(); }
