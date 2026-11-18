import EventEmitter from 'node:events';
import {check,baseline} from 'host:ee';
// Product default remains4096 total. The real process printer consumes baseline.
const guestCapacity=4096-baseline;
const emitters = [];
function fn() {}
for (let i = 0; i < 16; ++i) {
  const e = new EventEmitter().setMaxListeners(i % 2 ? Infinity : 0);emitters.push(e);
  for (let j = 0; j < Math.min(256,guestCapacity-i*256); ++j) e.on('event', fn);
}
check(guestCapacity);
for (const e of [emitters[0], new EventEmitter()]) {
  try { e.on('more', fn);throw new Error('default quota bypassed'); }
  catch (error) { if (!(error instanceof RangeError) || error.code !== 'ERR_QAPLET_LIMIT') throw error; }
}
emitters[0].removeAllListeners();check(guestCapacity-256);
for (let i = 0; i < 256; ++i) emitters[0].once('event', fn);
check(guestCapacity);emitters[0].emit('event');check(guestCapacity-256);
globalThis.retainedEmitters = emitters;
