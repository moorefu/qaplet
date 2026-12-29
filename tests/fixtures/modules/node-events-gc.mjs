import EventEmitter from 'node:events';
import {baseline, check, collect} from 'host:ee';

if (Object.prototype.toString.call(new EventEmitter()) !== '[object Object]') throw new Error('emitter object brand');
const capacity = 4096 - baseline;
check(0);
for (let round = 0; round < 2; ++round) {
  let reachable = makeBatch();
  check(capacity);
  try {
    new EventEmitter().on('overflow', () => {});
    throw new Error('default listener quota bypassed');
  } catch (error) {
    if (!(error instanceof RangeError) || error.code !== 'ERR_QAPLET_LIMIT') throw error;
  }
  collect(capacity);
  if (reachable[capacity - 1].listeners('cycle')[0]() !== reachable[capacity - 1]) {
    throw new Error('reachable listener cycle');
  }
  reachable = null;
  // Reuse quota before the Host explicitly collects the unreachable batch.
  // The identical reservation failed above while those listeners were live.
  const next = new EventEmitter().on('overflow', () => {});
  check(1);
  next.removeAllListeners();
  collect(0);
}
const retained = new EventEmitter();
retained.on('one', () => 1).on('two', () => 2);
check(2);
globalThis.retainedEmitter = retained;
// End the creation frame before testing retirement of the batch.
function makeBatch() {
  const reachable = [];
  for (let i = 0; i < capacity; ++i) {
    const emitter = new EventEmitter();
    emitter.on('cycle', () => emitter);
    reachable.push(emitter);
  }
  return reachable;
}
