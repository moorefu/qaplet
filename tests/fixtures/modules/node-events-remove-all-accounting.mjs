import './node-events-remove-all-reentry.mjs';
import './node-events-remove-all-three.mjs';
import EventEmitter from 'node:events';
import {check} from 'host:ee';
check(0);
const e = new EventEmitter();
e.on('retained', () => {});e.on('retained', () => {});
check(2);
globalThis.retainedEmitter = e;
