import {createInterface} from 'node:readline';
import {PassThrough} from 'node:stream';
import {observe} from 'host:readline';

function assert(condition) { if (!condition) throw new Error('Low readline limit contract'); }
function refuse(operation) {
  try { operation(); }
  catch (error) {
    assert(error instanceof RangeError && error.code === 'ERR_QAPLET_LIMIT');
    return;
  }
  assert(false);
}

const input = new PassThrough();
observe(0);
const rl = createInterface({input, history: ['中', 'x'], historySize: Infinity});
const controller = new AbortController();
let answered = false;
rl.question('answer?', {signal: controller.signal}, value => { answered = value === 'äü'; });
observe(1);
rl.write('äü');
refuse(() => rl.write('x'));
refuse(() => { rl.history = ['中', 'xy']; });
refuse(() => { rl.history = ['', '', '']; });
assert(rl.history.join('') === '中x');
rl.write('\n');
assert(answered);
observe(2);
rl.close();
observe(3);

function existing() {}
input.on('data', existing);
refuse(() => createInterface({input, signal: controller.signal}));
assert(input.listenerCount('data') === 1 && input.listenerCount('end') === 0 &&
  input.listenerCount('close') === 0 && input.listenerCount('error') === 0);
input.resume();
refuse(() => createInterface({input, signal: AbortSignal.abort()}));
await new Promise(resolve => setImmediate(resolve));
assert(!input.isPaused());
input.removeListener('data', existing);
observe(4);
