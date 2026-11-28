import fs from 'node:fs';
import { open, readFile, writeFile } from 'node:fs/promises';
import { foreign, observe } from 'host:async-files';

await new Promise((resolve, reject) => fs.read(foreign, Buffer.alloc(1), 0, 1, 0, error => {
  if (error?.code === 'EBADF' && error.syscall === 'read') resolve();
  else reject(new Error('A foreign descriptor was accepted'));
}));

const pending = open('guarded.txt', 'r');
try {
  await open('guarded.txt', 'w');
  throw new Error('Concurrent file admission bypassed the limit');
} catch (error) {
  if (!(error instanceof RangeError) || error.code !== 'ERR_QAPLET_LIMIT') throw error;
}
const file = await pending;
await file.close();
try {
  await writeFile('guarded.txt', '123456789');
  throw new Error('Whole-file admission bypassed the limit');
} catch (error) {
  if (!(error instanceof RangeError) || error.code !== 'ERR_QAPLET_LIMIT') throw error;
}
if (await readFile('guarded.txt', 'utf8') !== 'abc') throw new Error('Rejected operations changed the file');
const next = await open('guarded.txt', 'r');
observe(next.fd);
const controller = new AbortController();
const reading = readFile(next, { signal: controller.signal });
controller.abort('borrowed');
const closing = next.close();
try {
  await reading;
  throw new Error('Aborted borrowed read succeeded');
} catch (error) {
  if (error.name !== 'AbortError' || error.code !== 'ABORT_ERR' || error.cause !== 'borrowed') throw error;
}
await closing;
if (next.fd !== -1) throw new Error('Close after Abort failed');
