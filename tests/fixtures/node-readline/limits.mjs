import {createInterface} from 'node:readline';
import {createInterface as createPromiseInterface} from 'node:readline/promises';
import {PassThrough} from 'node:stream';
import {writeFileSync} from 'node:fs';

const events = [];
function assert(condition) {
  if (!condition) throw new Error('Readline resource contract failed: ' + JSON.stringify(events));
}
function limit(operation) {
  try { operation(); }
  catch (error) {
    events.push([error.name, error.code]);
    assert(error instanceof RangeError && error.code === 'ERR_QAPLET_LIMIT');
    return;
  }
  assert(false);
}

const input = new PassThrough();
const rl = createInterface({input, historySize: Infinity, history: Array(30).fill('é')});
assert(rl.history.length === 30);
rl.on('line', line => events.push(['line', line.length]));
rl.write('a'.repeat(65532));
rl.write('😀\n');
rl.write('e'.repeat(65535));
limit(() => rl.write('é'));
rl.write('Z\n');
limit(() => { rl.history = Array(31).fill(''); });
limit(() => { rl.history = ['中'.repeat(87382)]; });
assert(rl.history.length === 30);
rl.history = ['中'.repeat(87381), 'x'];
assert(rl.history.length === 2);
rl.close();

const asynchronous = new PassThrough();
const question = createPromiseInterface({input: asynchronous});
let closes = 0;
question.on('line', () => assert(false));
question.on('close', () => closes++);
const over = question.question('> ');
asynchronous.write('x'.repeat(65537));
const error = await over.catch(error => error);
assert(error instanceof RangeError && error.code === 'ERR_QAPLET_LIMIT' && closes === 1);
events.push(['asynchronous question', error.name, error.code, closes]);
writeFileSync('result.json', JSON.stringify(events) + '\n');
