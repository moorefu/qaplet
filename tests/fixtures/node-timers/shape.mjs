import * as callbacks from 'node:timers';
import * as promises from 'timers/promises';

function check(condition, label) {
  if (!condition) throw new Error(label);
}

const timerNames = ['clearImmediate', 'clearInterval', 'clearTimeout', 'setImmediate', 'setInterval', 'setTimeout'];
const promiseNames = ['setImmediate', 'setTimeout'];
const bare = await import('timers');
const prefixed = await import('node:timers/promises');
for (const [actual, alias, names] of [[callbacks, bare, timerNames], [promises, prefixed, promiseNames]]) {
  check(Object.keys(actual).sort().join() === [...names, 'default'].sort().join(), 'named exports');
  check(Object.keys(actual.default).sort().join() === names.join(), 'default exports');
  for (const name of names) {
    check(typeof actual[name] === 'function' && actual[name] === alias[name] &&
      actual[name] === actual.default[name], 'export identity: ' + name);
  }
}

const timeout = callbacks.setTimeout(() => { throw new Error('timeout should be cleared'); }, 1000);
const immediate = callbacks.setImmediate(() => { throw new Error('immediate should be cleared'); });
for (const handle of [timeout, immediate]) {
  for (const name of ['ref', 'unref', 'hasRef']) check(typeof handle[name] === 'function', 'handle: ' + name);
  check(!('close' in handle) && !(Symbol.dispose in handle) && !(Symbol.toPrimitive in handle), 'unsupported handle methods');
}
check(typeof timeout.refresh === 'function' && !('refresh' in immediate), 'refresh only on timeout');
callbacks.clearTimeout(timeout);
callbacks.clearImmediate(immediate);

const result = promises.setImmediate(42);
check(result instanceof Promise && !('ref' in result) && await result === 42, 'promise timer result');
let missingMethod;
try { promises.default.setInterval(1); } catch (error) { missingMethod = error; }
check(missingMethod instanceof TypeError && missingMethod.code === undefined, 'missing method shape');
check(!('setInterval' in promises) && !('setInterval' in promises.default), 'Promise interval absence');
check(!('scheduler' in promises) && !('scheduler' in promises.default), 'scheduler absence');

let missingExport;
try { await import('./missing-promise-interval.mjs'); } catch (error) { missingExport = error; }
check(missingExport instanceof SyntaxError && missingExport.code === undefined, 'missing export shape');
