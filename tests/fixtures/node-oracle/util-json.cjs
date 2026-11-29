'use strict';
const { format } = require('node:util');
const { writeFileSync } = require('node:fs');

let tagReads = 0;
function unexpectedTag() {
  ++tagReads;
  throw new Error('Unexpected Symbol.toStringTag access');
}
const ordinary = {value: 1, [Symbol.toStringTag]: 'Number'};
const accessor = Object.defineProperty({value: 2}, Symbol.toStringTag, {get: unexpectedTag});
const boxed = Object.defineProperty(new Number(3), Symbol.toStringTag, {get: unexpectedTag});
let valueReads = 0;
boxed.valueOf = function () { ++valueReads; return 4; };
const proxy = new Proxy(boxed, {
  get(target, key, receiver) {
    if (key === Symbol.toStringTag) unexpectedTag();
    if (key === 'valueOf') throw new Error('Unexpected Proxy unboxing');
    return Reflect.get(target, key, receiver);
  },
});
const string = Object.defineProperty(new String('5'), Symbol.toStringTag, {value: 'Boolean'});
let toJSONKey;
const nested = {count: {toJSON(key) { toJSONKey = key; return boxed; }}};
const boolean = Object.defineProperty(new Boolean(false), Symbol.toStringTag, {value: 'Object'});
boolean.valueOf = () => { throw new Error('Unexpected Boolean coercion'); };
const bigint = Object.defineProperty(Object(1n), Symbol.toStringTag, {value: 'Object'});
let bigIntError;
try { format('%j', bigint); }
catch (error) { bigIntError = error.name; }
let bigIntReads = 0;
let toJSONBigIntError;
Object.defineProperty(BigInt.prototype, 'toJSON', {
  configurable: true,
  get() { ++bigIntReads; return () => 2n; },
});
try { format('%j', 1n); }
catch (error) { toJSONBigIntError = error.name; }
finally { delete BigInt.prototype.toJSON; }
const cycle = {text: 'x'.repeat(1024 * 1024 + 1)};
let cycleReads = 0;
Object.defineProperty(cycle, 'self', {
  enumerable: true,
  get() { ++cycleReads; return this; },
});
const formatted = [ordinary, accessor, boxed, string, nested, boolean, cycle].map(value => format('%j', value));
delete boxed.valueOf;
formatted.push(format('%j', proxy));
writeFileSync('result.json', JSON.stringify({
  formatted, tagReads, valueReads, toJSONKey, bigIntError, bigIntReads, toJSONBigIntError, cycleReads,
}) + '\n');
