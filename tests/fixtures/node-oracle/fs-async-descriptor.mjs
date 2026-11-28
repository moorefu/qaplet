import fs from 'node:fs';

const fd = fs.openSync('transfer.txt', 'w+');
const source = Buffer.from('abc');
await new Promise((resolve, reject) => {
  fs.write(fd, source, 0, 3, null, (error, count, buffer) => {
    if (error) return reject(error);
    if (count !== 3 || buffer !== source) return reject(new Error('Invalid write result'));
    resolve();
  });
});

const output = Buffer.alloc(6);
const [count, bytes] = await new Promise((resolve, reject) => {
  fs.read(fd, output, 1, 5, 0, (error, count, buffer) => {
    if (error) reject(error);
    else resolve([count, buffer]);
  });
});
if (count !== 3 || bytes !== output || bytes.toString('utf8', 1, 4) !== 'abc') {
  throw new Error('Invalid short read');
}
if (fs.readSync(fd, Buffer.alloc(1), 0, 1, null) !== 0) {
  throw new Error('Positioned read changed the current cursor');
}

await new Promise((resolve, reject) => fs.close(fd, error => error ? reject(error) : resolve()));
await new Promise((resolve, reject) => {
  fs.read(fd, output, 0, 1, null, error => {
    if (error?.code === 'EBADF' && error.syscall === 'read') resolve();
    else reject(new Error('Closed descriptor was not rejected'));
  });
});
fs.writeFileSync('result.txt', 'positioned short read and descriptor close');
