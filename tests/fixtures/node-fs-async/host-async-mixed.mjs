import fs from 'node:fs';
import { observe } from 'host:async-files';

function expectError(code, syscall, call) {
  try {
    call();
  } catch (error) {
    if (error instanceof Error && error.code === code && error.syscall === syscall) return;
    throw error;
  }
  throw new Error(`Expected ${code} from ${syscall}`);
}

fs.writeFileSync('mixed.txt', 'abc');
const fd = fs.openSync('mixed.txt', 'r+');
const read = () => new Promise((resolve, reject) => {
  fs.read(fd, Buffer.alloc(1), 0, 1, null, (error, count, value) => {
    if (error) reject(error);
    else if (count !== 1) reject(new Error('Unexpected short read'));
    else resolve(value.toString());
  });
});

const first = read();
expectError('EBUSY', 'close', () => fs.closeSync(fd));
expectError('EBUSY', 'read', () => fs.readSync(fd, Buffer.alloc(1), 0, 1, null));
expectError('EBUSY', 'write', () => fs.writeSync(fd, 'x', 0));
expectError('EBUSY', 'fstat', () => fs.readFileSync(fd));
expectError('EBUSY', 'write', () => fs.writeFileSync(fd, 'x'));
expectError('EBUSY', 'write', () => fs.appendFileSync(fd, 'x'));
if (await first !== 'a') throw new Error('Rejected calls changed the first read');

const second = Buffer.alloc(1);
if (fs.readSync(fd, second, 0, 1, null) !== 1 || second.toString() !== 'b') {
  throw new Error('Descriptor or cursor was lost after the read');
}
const third = read();
const closed = new Promise((resolve, reject) => fs.close(fd, error => error ? reject(error) : resolve()));
expectError('EBADF', 'close', () => fs.closeSync(fd));
if (await third !== 'c') throw new Error('Async close interrupted an accepted read');
await closed;
expectError('EBADF', 'write', () => fs.writeSync(fd, 'x'));

const reader = fs.openSync('mixed-close.fifo', 'r');
expectError('ERR_QAPLET_LIMIT', undefined, () => fs.openSync('mixed.txt', 'r'));
observe(reader);
fs.closeSync(reader);
