import fs from 'node:fs';
import { appendFile, open, readFile, writeFile } from 'node:fs/promises';

await writeFile('whole.txt', 'ab');
await appendFile('whole.txt', '63', 'hex');
const path = new URL('./whole.txt', import.meta.url);
if (await readFile(path, 'utf8') !== 'abc') throw new Error('Invalid whole-file result');

const fd = fs.openSync('whole.txt', 'r+');
fs.readSync(fd, Buffer.alloc(1), 0, 1, null);
const borrowed = await new Promise((resolve, reject) => {
  fs.readFile(fd, 'utf8', (error, data) => error ? reject(error) : resolve(data));
});
if (borrowed !== 'bc') throw new Error('Existing fd cursor was ignored');
await new Promise((resolve, reject) => {
  fs.writeFile(fd, 'd', error => error ? reject(error) : resolve());
});
fs.closeSync(fd);

const handle = await open(path, 'r+');
if (await readFile(handle, 'utf8') !== 'abcd') throw new Error('Existing FileHandle read failed');
await appendFile(handle, 'e', 'utf8');
await handle.close();

const signal = AbortSignal.abort('proof');
try {
  await writeFile(path, 'should not truncate', { signal });
  throw new Error('Aborted write succeeded');
} catch (error) {
  if (error.name !== 'AbortError' || error.code !== 'ABORT_ERR' || error.cause !== 'proof') throw error;
}
if (await readFile(path, 'utf8') !== 'abcde') throw new Error('Pre-aborted write changed the file');
fs.writeFileSync('result.txt', 'whole-file encodings, caller ownership, and AbortError');
