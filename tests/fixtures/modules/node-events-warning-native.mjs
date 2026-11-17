import EventEmitter from 'node:events';
import {check} from 'host:ee';
import {onEvent} from 'qaplet:events';
let resume;
const waiting = new Promise(resolve => { resume = resolve; });
onEvent(() => resume());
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
await waiting;
for (const e of emitters) e.removeAllListeners();
const recovered = new EventEmitter();
for (let i = 0; i < 11; ++i) recovered.on('recovered', () => {});
check(11);
globalThis.retainedEmitter = recovered;
