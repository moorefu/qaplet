import fs, { mkdirSync, rmSync } from 'node:fs';
import { resolve, toNamespacedPath } from 'node:path';

function equal(actual, expected) {
  if (!Object.is(actual, expected)) throw new Error(`${actual} !== ${expected}`);
}

const first = mkdirSync('tree/one/two', { recursive: true, mode: '700' });
equal(first, process.platform === 'win32' ? toNamespacedPath(resolve('tree')) : 'tree');
equal(mkdirSync('tree/one/two', { recursive: true }), undefined);
equal(fs.statSync('tree/one/two').isDirectory(), true);

fs.writeFileSync('tree/one/two/leaf', 'seed');
equal(rmSync('tree/one/two/leaf'), undefined);
equal(fs.existsSync('tree/one/two/leaf'), false);
equal(rmSync('tree/one/two/leaf', { force: true }), undefined);
let directoryFailure;
try { rmSync('tree/one/two'); } catch (error) { directoryFailure = error; }
equal(directoryFailure?.constructor.name, 'SystemError');
equal(directoryFailure.code, 'ERR_FS_EISDIR');
equal(directoryFailure.syscall, 'rm');
equal(directoryFailure.path, 'tree/one/two');

let missingFailure;
try { rmSync('tree/one/two/missing'); } catch (error) { missingFailure = error; }
equal(missingFailure?.code, 'ENOENT');
equal(missingFailure.syscall, 'lstat');
equal(missingFailure.path, process.platform === 'win32' ? resolve('tree/one/two/missing') : 'tree/one/two/missing');
