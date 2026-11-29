import fs from 'node:fs';
import { Readable } from 'node:stream';

fs.writeFileSync('input.txt', 'abcdef');
const owned = fs.createReadStream('input.txt');
if (!(owned instanceof Readable) || owned.readableHighWaterMark !== 65536) {
  throw new Error('Path factory must return a Readable with a 64 KiB highWaterMark');
}
const order = [];
let file;
const chunks = [];
await new Promise((resolve, reject) => {
  owned.on('open', fd => { file = fd; order.push('open'); });
  owned.on('ready', () => order.push('ready'));
  owned.on('data', chunk => chunks.push(chunk.toString()));
  owned.on('end', () => order.push('end'));
  owned.on('error', reject);
  owned.on('close', () => { order.push('close'); resolve(); });
});
if (chunks.join('') !== 'abcdef' || order.join() !== 'open,ready,end,close' ||
    owned.bytesRead !== 6 || owned.fd !== null || !owned.closed) {
  throw new Error('Path stream data or lifecycle differs');
}
try {
  fs.readSync(file, Buffer.alloc(1), 0, 1, null);
  throw new Error('Owned descriptor still usable');
} catch (error) {
  if (error.code !== 'EBADF') throw error;
}

const fd = fs.openSync('input.txt', 'r');
const borrowed = fs.createReadStream(undefined, { fd, autoClose: false, start: 1, end: 3, encoding: 'utf8' });
let value = '';
let closed = false;
await new Promise((resolve, reject) => {
  borrowed.on('data', chunk => { value += chunk; });
  borrowed.on('error', reject);
  borrowed.on('end', resolve);
  borrowed.on('close', () => { closed = true; });
});
const first = Buffer.alloc(1);
try {
  if (closed || borrowed.destroyed || borrowed.fd !== fd || value !== 'bcd' ||
      fs.readSync(fd, first, 0, 1, null) !== 1 || first.toString() !== 'a') {
    throw new Error('Borrowed positioned stream changed descriptor ownership or cursor');
  }
} finally {
  fs.closeSync(fd);
}
