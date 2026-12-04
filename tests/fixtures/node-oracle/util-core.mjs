import util, {callbackify, inspect, inherits, promisify} from 'node:util';
import bare from 'util';
import {createRequire, isBuiltin} from 'node:module';
import {writeFileSync} from 'node:fs';
import {Writable} from 'node:stream';

const require = createRequire(import.meta.url);
const same = (actual, expected) => {
  if (!Object.is(actual, expected)) throw new Error('Expected ' + String(expected) + '; received ' + String(actual));
};
const identity = [util === bare, util === require('node:util'), inspect === util.inspect, isBuiltin('util')];
identity.forEach(value => same(value, true));

function Parent() {}
Parent.prototype.read = function () { return this.value; };
function Child(value) { this.value = value; }
Child.prototype.attached = true;
inherits(Child, Parent);
const instance = new Child(18);
same(instance.read(), 18);
same(instance.attached, true);
same(instance instanceof Parent, true);
same(Child.super_, Parent);
same(Object.keys(Child).includes('super_'), false);

const sync = new Error('sync');
function legacy(input, cb) {
  if (input === 'throw') throw sync;
  if (input === 'fail') return cb(sync);
  cb(null, input + this.value, 'ignored');
  cb(new Error('too late'));
}
const convert = promisify(legacy);
same(convert.name, 'legacy');
same(convert.length, 2);
same(promisify(convert), convert);
same(await convert.call(instance, 2), 20);
same(await convert.call(instance, 'throw').catch(reason => reason), sync);
same(await convert.call(instance, 'fail').catch(reason => reason), sync);
function custom() {}
const replacement = () => Promise.resolve(42);
custom[promisify.custom] = replacement;
same(promisify(custom), replacement);
same(replacement[promisify.custom], replacement);
same(promisify.custom, Symbol.for('nodejs.util.promisify.custom'));

function promised(value) { return value ? Promise.resolve(this.value + value) : Promise.reject(0); }
const onResult = callbackify(promised);
same(onResult.name, 'promisedCallbackified');
same(onResult.length, 2);
const order = [];
await new Promise(resolve => {
  const returned = onResult.call(instance, 3, function (error, value) {
    same(this, instance);
    same(error, null);
    same(value, 21);
    order.push('callback');
    resolve();
  });
  same(returned, undefined);
  order.push('return');
  Promise.resolve().then(() => order.push('promise'));
});
same(order.join(','), 'return,promise,callback');
await new Promise(resolve => onResult.call(instance, 0, function (error) {
  same(this, instance);
  same(error instanceof Error, true);
  same(error.code, 'ERR_FALSY_VALUE_REJECTION');
  same(error.reason, 0);
  resolve();
}));
const captures = [];
for (const call of [
  () => util.styleText('invalid-style', 'x', {validateStream: false}),
  () => util.styleText('red', 1),
  () => util.stripVTControlCharacters(1),
  () => promisify(null),
  () => callbackify(2),
  () => onResult(1, null),
  () => inherits(function () {}, () => {}),
]) {
  try { call(); throw new Error('expected a TypeError'); }
  catch (error) { captures.push([error instanceof TypeError, error.code]); }
}
const cycle = {label: 'ok'};
cycle.self = cycle;
const getter = {get word() { return 'read'; }};
const options = {colors: true, sorted: true, numericSeparator: true};
const customValue = {[inspect.custom](depth) { return 'custom:' + depth; }};
const compactValue = { left: [1, 2], right: { child: [3, 4] } };
const colors = [
  util.styleText('#aB0', 'rgb', {validateStream: false}),
  util.styleText(['bold', 'red'], 'red\x1b[39mplain', {validateStream: false}),
  util.styleText('red', 'regular file'),
  util.styleText('red', 'not a tty', {stream: new Writable({write(_c, _e, cb) { cb(); }})}),
  util.stripVTControlCharacters('\x1b]8;;https://example.com\x1b\\label\x1b]8;;\x1b\\\x9b31m!\x1b[0m'),
];
writeFileSync('result.json', JSON.stringify({
  identity, order, captures, colors,
  formatting: [
    util.format('%s %d %i %f %j %% %c', 'x', -0, '7tail', '8.5x', {ok: true}, 'color'),
    util.format('%j', cycle), util.format('%o', [1, 2]),
    util.format('x=%s', {nested: {a: 1}}),
    util.format('literal %s'), util.format('%%', 'extra'), util.format(Symbol('x'), 123n),
  ],
  inspections: [inspect(cycle), inspect(getter), inspect(getter, {getters: true}),
    inspect(customValue), inspect({z: 1234, a: 2}, options),
    inspect({nested: {a: 1}}, {depth: 0}), inspect('abcde', {maxStringLength: 3}),
    inspect(new Map([[1, 'one']])), inspect(new Set([1, 2])),
    inspect(compactValue, {compact: false}), inspect(compactValue, {compact: 0}),
    inspect(compactValue, {compact: true}),
  ],
}) + '\n');
