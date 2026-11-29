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
const cycleAfterText = {text: emoji};
let cycleReads = 0;
Object.defineProperty(cycleAfterText, 'self', {
  enumerable: true,
  get() { ++cycleReads; return this; },
});
if (format('%j', cycleAfterText) !== '[Circular]' || cycleReads !== 1)
  throw new Error('A later cycle replaces tentative JSON text');
rejects(() => format('prefix %j', cycleAfterText));
if (cycleReads !== 2) throw new Error('JSON read the cycle getter more than once');
const sentinel = new Error('later getter');
const throwsAfterText = {text: emoji, get value() { throw sentinel; }};
try {
  format('%j', throwsAfterText);
  throw new Error('Expected later getter to throw');
} catch (error) {
  if (error !== sentinel) throw error;
}
rejects(() => inspect(accents + 'é'));
const named = name => Object.defineProperty(function () {}, 'name', {value: name});
if (inspect(named('abcd')) !== '[Function: abcd]' ||
    inspect({abcdefghi: 1}) !== '{ abcdefghi: 1 }')
  throw new Error('Exact inspect layout budget');
rejects(() => inspect(named('abcde')));
rejects(() => inspect({abcdefghij: 1}));
rejects(() => inspect(Object.create({constructor: {name: accents}})));
rejects(() => inspect(new Map([['abcd', 'efgh']])));
const error = new Error('123456789');
Object.defineProperties(error, {name: {value: 'abcdef'}, stack: {value: undefined}});
rejects(() => inspect(error));
rejects(() => inspect({}, {showProxy: true}), 'ERR_QAPLET_UNSUPPORTED');
rejects(() => inspect({}, {compact: 2}), 'ERR_QAPLET_UNSUPPORTED');
rejects(() => console.log(emoji));

console.log('ok');
console.error('other?');
rejects(() => console.debug('xy')); // Instance queue after two accepted writes.
rejects(() => console.info('123456789')); // Per-side queue, including LF.
sample();
