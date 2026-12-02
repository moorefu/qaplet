import fs from 'node:fs';
import { observe } from 'host:async-files';

function expectError(code, syscall, call) {
  try {
    call();
  } catch (error) {
    if (error instanceof Error && error.code === code && error.syscall === syscall) return;
    throw error;
  }
  throw new Error('Missing ' + code + ' from ' + syscall);
}

const fd = fs.openSync('mixed.txt', 'r+');
const first = Buffer.alloc(1);
if (fs.readSync(fd, first, 0, 1, null) !== 1 || first.toString() !== 'a') {
  throw new Error('Unexpected first byte');
}
const order = [];
const read = new Promise((resolve, reject) => {
  fs.read(fd, Buffer.alloc(2), 0, 2, null, (error, count, bytes) => {
    order.push('read');
    if (error) reject(error);
    else if (count !== 2 || bytes.toString() !== 'bc') reject(new Error('Lost the logical fd cursor'));
    else resolve();
  });
});
expectError('EBUSY', 'close', () => fs.closeSync(fd));
expectError('EBUSY', 'read', () => fs.readSync(fd, Buffer.alloc(1), 0, 1, null));
expectError('EBUSY', 'write', () => fs.writeSync(fd, 'x', 0));
expectError('EBUSY', 'fstat', () => fs.readFileSync(fd));
expectError('EBUSY', 'write', () => fs.writeFileSync(fd, 'x'));
expectError('EBUSY', 'write', () => fs.appendFileSync(fd, 'x'));

const close = new Promise((resolve, reject) => {
  fs.close(fd, error => {
    order.push('close');
    if (error) reject(error);
    else resolve();
  });
});
expectError('EBADF', 'close', () => fs.closeSync(fd));
expectError('ERR_QAPLET_LIMIT', undefined, () => fs.openSync('mixed.txt', 'r'));
if (order.length) throw new Error('A callback ran before the Host released the executor');
observe(fd);

await Promise.all([read, close]);
if (order.join(',') !== 'read,close') throw new Error('Close callback did not follow the accepted read');
expectError('EBADF', 'write', () => fs.writeSync(fd, 'x'));
const reopened = fs.openSync('mixed.txt', 'r');
if (reopened === fd || fs.readFileSync(reopened, 'utf8') !== 'abc') {
  throw new Error('The retired descriptor or rejected writes affected the reopened file');
}
fs.closeSync(reopened);
observe(reopened);
