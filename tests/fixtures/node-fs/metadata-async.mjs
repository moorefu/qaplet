import fs, { lstat, stat, Stats } from 'node:fs';
import promises, { lstat as lstatPromise, stat as statPromise } from 'node:fs/promises';

function equal(actual, expected) {
  if (!Object.is(actual, expected)) throw new Error(`${actual} !== ${expected}`);
}

fs.writeFileSync('metadata.txt', 'hello');
equal(fs.promises, promises);
equal(fs.stat, stat);
equal(fs.lstat, lstat);
equal(promises.stat, statPromise);
equal(promises.lstat, lstatPromise);

const trace = [];
const file = await new Promise((resolve, reject) => {
  stat('metadata.txt', (error, value) => {
    trace.push('callback');
    error ? reject(error) : resolve(value);
  });
  process.nextTick(() => trace.push('tick'));
  trace.push('return');
});
equal(trace.join(','), 'return,tick,callback');
equal(file instanceof Stats, true);
equal(file.size, 5);
equal((await lstatPromise('.')).isDirectory(), true);

const missing = await new Promise(resolve => lstat('missing', error => resolve(error)));
equal(missing.constructor, Error);
equal(missing.code, 'ENOENT');
equal(missing.syscall, 'lstat');
let invalid;
const rejected = statPromise(null);
try { await rejected; } catch (error) { invalid = error; }
equal(invalid?.constructor, TypeError);
equal(invalid.code, 'ERR_INVALID_ARG_TYPE');
