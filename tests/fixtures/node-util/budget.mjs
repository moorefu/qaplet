import {format, inspect} from 'node:util';
import {sample} from 'host:util';

function rejects(operation, code = 'ERR_QAPLET_LIMIT') {
  try {
    operation();
  } catch (error) {
    const Class = code === 'ERR_QAPLET_LIMIT' ? RangeError : TypeError;
    if (error instanceof Class && error.code === code) return;
    throw error;
  }
  throw new Error('Expected ' + code);
}

const emoji = '😀'.repeat(4);
const accents = 'é'.repeat(7);
if (format(emoji) !== emoji || inspect(accents) !== "'" + accents + "'")
  throw new Error('Exact UTF-8 limit');
rejects(() => format('%s!', emoji));
rejects(() => format('%j', Array(6).fill('é')));
rejects(() => inspect(accents + 'é'));
rejects(() => inspect({}, {showProxy: true}), 'ERR_QAPLET_UNSUPPORTED');
rejects(() => console.log(emoji));

console.log('ok');
console.error('other?');
rejects(() => console.debug('xy')); // Instance queue after two accepted writes.
rejects(() => console.info('123456789')); // Per-side queue, including LF.
sample();
