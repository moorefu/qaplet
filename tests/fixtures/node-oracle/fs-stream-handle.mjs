import { createReadStream, createWriteStream, readFileSync, writeFileSync } from 'node:fs';
import { open } from 'node:fs/promises';

writeFileSync('input.txt', 'A😀éZ');
const handle = await open('input.txt', 'r');
const read = handle.createReadStream({ autoClose: false, highWaterMark: 2, encoding: 'utf8' });
let value = '';
for await (const text of read) value += text;
if (value !== 'A😀éZ' || read.fd !== handle.fd || read.closed) {
  throw new Error('Borrowed FileHandle or cross-chunk decoding differs');
}
const pos = Buffer.alloc(1);
if ((await handle.read(pos, 0, 1, 0)).bytesRead !== 1 || pos.toString() !== 'A') {
  throw new Error('Borrowed read stream closed the handle');
}
await handle.close();

const target = await open('output.txt', 'w+');
const writer = createWriteStream(undefined, { fd: target, emitClose: false });
let emittedClose = false;
writer.on('close', () => { emittedClose = true; });
await new Promise((resolve, reject) => {
  writer.on('error', reject);
  writer.on('finish', resolve);
  writer.end('written');
});
await target.close();
if (target.fd !== -1 || emittedClose || readFileSync('output.txt', 'utf8') !== 'written') {
  throw new Error('Suppressed close event altered FileHandle retirement');
}

const other = await open('input.txt', 'r');
const stream = createReadStream(undefined, { fd: other });
const lifecycle = [];
const retired = new Promise((resolve, reject) => {
  stream.on('error', reject);
  stream.on('close', () => { lifecycle.push('stream'); resolve(); });
});
const pending = other.read(Buffer.alloc(1), 0, 1, 0).then(({ bytesRead }) => {
  if (bytesRead !== 1) throw new Error('Close lost accepted read result');
  lifecycle.push('read');
});
const closing = other.close().then(() => { lifecycle.push('handle'); });
await Promise.all([pending, closing, retired]);
if (lifecycle.join() !== 'read,handle,stream' || other.fd !== -1 || !stream.closed) {
  throw new Error('Handle close did not wait for I/O and retire the attached stream');
}
