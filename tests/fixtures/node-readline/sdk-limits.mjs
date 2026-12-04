import {createInterface} from 'node:readline';
import {createInterface as createPromiseInterface} from 'node:readline/promises';
import {PassThrough} from 'node:stream';
import {Buffer} from 'node:buffer';
import {observe} from 'host:readline';

function assert(condition, detail = 'state') {
  if (!condition) throw new Error('Low readline limit contract: ' + detail);
}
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
rl.pause();
refuse(() => rl.write('\nok\n12345'));
assert(!answered && rl.paused && input.isPaused(), 'rejection keeps the question and pause');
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

const lines = [];
const redirected = createInterface({input: new PassThrough(), crlfDelay: Infinity});
redirected.on('line', line => lines.push(line));
redirected.write('ab\r');
refuse(() => redirected.write('\nok\n12345'));
redirected.write('\ncd\n');
assert(lines.join('|') === 'ab|cd', 'rejection keeps the CR and emits no lines');
redirected.close();

const binary = createPromiseInterface({input: new PassThrough()});
let binaryAnswer;
const pending = binary.question('binary?').then(value => { binaryAnswer = value; });
binary.write(Buffer.from([0xe4]));
refuse(() => binary.write(Buffer.from([0xb8, 0xad, 10, 49, 50, 51, 52, 53])));
await Promise.resolve();
assert(binaryAnswer === undefined, 'rejection does not resolve the promise question');
binary.write(Buffer.from([0xb8, 0xad, 10]));
await pending;
assert(binaryAnswer === '中', 'rejection keeps the incomplete UTF-8 sequence');
binary.close();
