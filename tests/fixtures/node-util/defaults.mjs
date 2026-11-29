import {format, inspect} from 'node:util';
import {isBuiltin, createRequire} from 'node:module';

function rejects(operation, type, code) {
  try { operation(); }
  catch (error) { if (error instanceof type && error.code === code) return; throw error; }
  throw new Error('Expected ' + code);
}
const require = createRequire(import.meta.url);
if (isBuiltin('node:console') || typeof console.Console !== 'undefined' ||
    typeof require('node:util').formatWithOptions !== 'undefined') throw new Error('Extra API advertised');
rejects(() => require('node:console'), TypeError, 'ERR_QAPLET_UNSUPPORTED');
rejects(() => require('node:util').formatWithOptions(), TypeError, undefined);

const MiB = 1024 * 1024;
const accent = 'é'.repeat(MiB / 2);
if (format(accent) !== accent ||
    inspect(accent.slice(1), {maxStringLength: null}) !== "'" + accent.slice(1) + "'")
  throw new Error('Wrong exact byte boundary');
rejects(() => format('%s!', accent), RangeError, 'ERR_QAPLET_LIMIT');
rejects(() => inspect(accent, {maxStringLength: null}), RangeError, 'ERR_QAPLET_LIMIT');
rejects(() => console.warn(accent), RangeError, 'ERR_QAPLET_LIMIT');
console.log(accent.slice(1) + '.');
console.error('default text budget verified');
