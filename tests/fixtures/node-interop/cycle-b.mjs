import { value } from './cycle-a.mjs';
globalThis.interopTrace.push('b');
export function readA() { return value; }
