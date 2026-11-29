import fs, { statSync, lstatSync, Stats } from 'node:fs';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

function equal(actual, expected) {
  if (!Object.is(actual, expected)) throw new Error(`${actual} !== ${expected}`);
}

fs.writeFileSync('metadata.txt', 'hello');
equal(fs.statSync, statSync);
equal(fs.lstatSync, lstatSync);
equal(fs.Stats, Stats);
const file = statSync(pathToFileURL(resolve('metadata.txt')));
equal(file instanceof Stats, true);
equal(file.isFile(), true);
equal(file.isDirectory(), false);
equal(file.isSymbolicLink(), false);
equal(file.size, 5);
equal(file.mtime instanceof Date, true);
equal(Number.isFinite(file.mtimeMs), true);
const time = lstatSync('metadata.txt');
time.mtimeMs = -1000.6;
const firstDate = time.mtime;
equal(firstDate.valueOf(), -1001);
time.mtimeMs = 1234.9;
equal(time.mtime, firstDate);
const replacement = new Date(1);
time.mtime = replacement;
equal(time.mtime, replacement);
equal(lstatSync('.').isDirectory(), true);

for (const [operation, syscall] of [[statSync, 'stat'], [lstatSync, 'lstat']]) {
  equal(operation('missing', { throwIfNoEntry: false }), undefined);
  let failure;
  try { operation('missing'); } catch (error) { failure = error; }
  equal(failure?.constructor, Error);
  equal(failure.code, 'ENOENT');
  equal(failure.syscall, syscall);
  equal(failure.path, process.platform === 'win32' ? resolve('missing') : 'missing');
  equal(failure.errno < 0, true);
}
