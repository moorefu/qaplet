import EventEmitter from 'node:events';
import {check,mark} from 'host:ee';
const e = new EventEmitter();
e.on('removeListener', () => mark());e.on('retained', () => mark());
globalThis.retainedEmitter = e;check(2);
const held = [];
try { for (;;) held.push(new ArrayBuffer(65536)); } catch {}
Promise.resolve().then(() => mark());
