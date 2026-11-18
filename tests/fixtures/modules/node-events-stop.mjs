import EventEmitter from 'node:events';
import {check,stop,mark} from 'host:ee';
const e = new EventEmitter();
e.on('removeListener', () => mark());e.on('retained', () => mark());
globalThis.retainedEmitter = e;check(2);
Promise.resolve().then(() => mark());stop();
for (;;) {}
