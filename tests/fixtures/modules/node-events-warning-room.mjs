import EventEmitter from 'node:events';
import {check} from 'host:ee';
const e = new EventEmitter().setMaxListeners(1);
e.on('value', () => {});
try { e.on('value', () => {});throw new Error('warning admitted without auxiliary room'); }
catch (error) { if (!(error instanceof RangeError) || error.code !== 'ERR_QAPLET_LIMIT') throw error; }
if (e.listenerCount('value') !== 1) throw new Error('rejected registration accepted');
check(1);globalThis.retainedEmitter = e;
