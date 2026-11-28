import fs from 'node:fs';
import promises, { open } from 'node:fs/promises';

if (fs.promises !== promises) throw new Error('Promise provider identity changed');
const handle = await open('handle.txt', 'w+');
const descriptor = handle.fd;
const data = Buffer.from('abc');
const written = await handle.write(data, 0, data.length, null);
if (written.bytesWritten !== 3 || written.buffer !== data) throw new Error('Invalid write result');
const status = await handle.stat();
if (!status.isFile() || status.isDirectory() || status.size !== 3) throw new Error('Invalid file stats');

const output = Buffer.alloc(8);
const results = [];
const reading = handle.read(output, 1, output.length - 1, 0).then(result => {
  if (result.bytesRead !== 3 || result.buffer !== output || output.toString('utf8', 1, 4) !== 'abc') {
    throw new Error('Invalid short read');
  }
  results.push('read');
});
const closing = handle.close().then(() => results.push('close'));
await Promise.all([reading, closing, handle.close()]);
if (results.join(',') !== 'read,close' || handle.fd !== -1) throw new Error('Closed before in-flight read');
await handle.close();
try {
  fs.readSync(descriptor, output, 0, 1, null);
  throw new Error('Retired fd still works');
} catch (error) {
  if (error.code !== 'EBADF') throw error;
}
const idle = await open('handle.txt', 'r');
const closed = idle.close();
if (idle.fd !== -1) throw new Error('Idle close did not revoke fd immediately');
await closed;
fs.writeFileSync('result.txt', 'filehandle stat, positioned short read, and in-flight close');
