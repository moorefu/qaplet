import EventEmitter from 'node:events';
import {check} from 'host:ee';
const emitters = [];
function fn() {}
for (let i = 0; i < 16; ++i) {
  const e = new EventEmitter().setMaxListeners(i % 2 ? Infinity : 0);emitters.push(e);
  for (let j = 0; j < 256; ++j) e.on('event', fn);
}
check(4096);
for (const e of [emitters[0], new EventEmitter()]) {
  try { e.on('more', fn);throw new Error('default quota bypassed'); }
  catch (error) { if (!(error instanceof RangeError) || error.code !== 'ERR_QAPLET_LIMIT') throw error; }
}
emitters[0].removeAllListeners();check(3840);
for (let i = 0; i < 256; ++i) emitters[0].once('event', fn);
check(4096);emitters[0].emit('event');check(3840);
globalThis.retainedEmitters = emitters;
