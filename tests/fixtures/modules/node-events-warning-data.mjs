import EventEmitter from 'node:events';
import {check} from 'host:ee';
import {onEvent} from 'qaplet:events';
let resume;
const waiting = new Promise(resolve => { resume = resolve; });
onEvent(() => resume());
check(0);
const emitter = new EventEmitter().setMaxListeners(1);
let refused = false, accepted = 0, calls = 0;
for (let i = 0; i < 60; ++i) {
  const event = 'event' + i;
  emitter.on(event, () => ++calls);++accepted;
  try { emitter.on(event, () => ++calls);++accepted; }
  catch (error) {
    if (!(error instanceof RangeError) || error.code !== 'ERR_QAPLET_LIMIT') throw error;
    refused = true;
    if (emitter.listenerCount(event) !== 1) throw new Error('refused listener retained');
    break;
  }
}
if (!refused) throw new Error('aggregate warning data cap did not refuse');
for (const name of emitter.eventNames()) emitter.emit(name);
if (calls !== accepted) throw new Error('refused callback dispatched');
check(accepted);
globalThis.retainedEmitter = emitter;
await waiting;
emitter.removeAllListeners();
emitter.on('recovered', () => {});emitter.on('recovered', () => {});
check(2);
