// SPDX-License-Identifier: MIT
import fs, {fsync, fsyncSync, openSync, closeSync, writeSync, readSync} from 'node:fs';
import {open} from 'node:fs/promises';

function check(ok) { if (!ok) throw Error('fsync contract'); }
function synchronize(fd) {
  return new Promise((resolve, reject) => fsync(fd, err => err ? reject(err) : resolve()));
}
async function fails(code, fn) {
  try { await fn(); } catch (e) { check(e.code === code); return; }
  throw Error('Expected ' + code);
}
// The native Oracle runs in a fresh directory with no arguments.
const path = process.argv[2] ?? 'qaplet-fsync.tmp';
const fd = openSync(path, 'wx+');
try {
  writeSync(fd, 'a');
  check(fsyncSync(fd) === undefined);
  writeSync(fd, 'b');
  await synchronize(fd);
} finally { closeSync(fd); }
await fails('EBADF', () => fsyncSync(fd));
await fails('EBADF', () => synchronize(fd));
const handle = await open(path, 'a');
await handle.write('c');
const pending = handle.sync();
const close = handle.close();
check(await pending === undefined);
await close;
await fails('EBADF', () => handle.sync());
check(fs.readFileSync(path, 'utf8') === 'abc');
if (import.meta.url.startsWith('qjb:')) {
  const url = new URL('./data.txt', import.meta.url);
  const resource = openSync(url, 'r');
  try {
    await fails('EROFS', () => fsyncSync(resource));
    const pendingSync = synchronize(resource);
    let busy;
    try { fsyncSync(resource); } catch (e) { busy = e.code; }
    check(busy === 'EBUSY');
    await fails('EROFS', () => pendingSync);
    const b = new Uint8Array(1);
    check(readSync(resource, b, 0, 1, null) === 1 && b[0] === 97);
  } finally { closeSync(resource); }
  const file = await open(url, 'r');
  try { await fails('EROFS', () => file.sync()); } finally { await file.close(); }
}
if (process.argv[2] !== undefined) console.log('fsync ok');
