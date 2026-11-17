import EventEmitter from 'node:events';
import {check} from 'host:ee';
check(0);
const emitters = [];
let accepted = 0, refused = false, calls = 0;
for (let i = 0; i < 500; ++i) {
  const e = new EventEmitter();emitters.push(e);
  for (let j = 0; j < 10; ++j) { e.on('event', () => ++calls);++accepted; }
  try { e.on('event', () => ++calls);++accepted; }
  catch (error) {
    if (!(error instanceof RangeError) || error.code !== 'ERR_QAPLET_LIMIT') throw error;
    refused = true;break;
  }
}
if (!refused || accepted < 3) throw new Error('bounded warning queue did not refuse');
for (const e of emitters) e.emit('event');
if (calls !== accepted) throw new Error('rejected registration was accepted');
globalThis.retainedEmitters = emitters;
