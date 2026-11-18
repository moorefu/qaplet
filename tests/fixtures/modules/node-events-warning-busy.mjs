import EventEmitter from 'node:events';
import {check} from 'host:ee';
const e = new EventEmitter();
for (let i = 0; i < 12; ++i) e.on('event', () => {});
check(12);globalThis.retainedEmitter = e;
