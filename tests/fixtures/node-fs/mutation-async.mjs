import fs, { access, mkdir, rename, unlink } from 'node:fs';
import promises from 'node:fs/promises';
import { resolve } from 'node:path';

function equal(actual, expected) {
  if (!Object.is(actual, expected)) throw new Error(`${actual} !== ${expected}`);
}

const asPromise = (operation, ...arguments_) => new Promise((resolve, reject) => {
  operation(...arguments_, (error, value) => error ? reject(error) : resolve(value));
});
equal(fs.mkdir, mkdir);
const directory = 'mutations/a';
equal(typeof await asPromise(mkdir, directory, { recursive: true, mode: 0o700 }), 'string');
const oldPath = `${directory}/old`;
const newPath = `${directory}/new`;
fs.writeFileSync(oldPath, 'seed');
equal(await asPromise(access, oldPath, fs.constants.F_OK), undefined);
equal(await promises.rename(oldPath, newPath), undefined);
equal(fs.readFileSync(newPath, 'utf8'), 'seed');
equal(await asPromise(unlink, newPath), undefined);
let error;
try { await asPromise(rename, oldPath, newPath); } catch (failure) { error = failure; }
equal(error?.constructor, Error);
equal(error.code, 'ENOENT');
equal(error.syscall, 'rename');
equal(error.path, process.platform === 'win32' ? resolve(oldPath) : oldPath);
equal(error.dest, process.platform === 'win32' ? resolve(newPath) : newPath);
