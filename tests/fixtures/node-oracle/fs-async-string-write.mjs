import fs from 'node:fs';
import { open } from 'node:fs/promises';

const path = 'string-write.txt';
fs.writeFileSync(path, '......');
const fd = fs.openSync(path, 'r+');
const callbackWrite = (...args) => new Promise((resolve, reject) => {
  let returned = false;
  fs.write(fd, ...args, (error, count, value) => {
    if (error) reject(error);
    else if (!returned || count !== Buffer.byteLength(args[0]) || value !== args[0]) {
      reject(new Error('Invalid string write callback'));
    } else resolve();
  });
  returned = true;
});
await callbackWrite('é', 1, 'unknown');
await callbackWrite('A');
try {
  fs.write(fd, 'f', 3, 'HEX', () => { throw new Error('Odd hex reached the callback'); });
  throw new Error('Odd hex did not throw synchronously');
} catch (error) {
  if (!(error instanceof TypeError) || error.code !== 'ERR_INVALID_ARG_VALUE') throw error;
}
fs.closeSync(fd);

const file = await open(path, 'r+');
const output = await file.write('ø', 3, 'unknown');
if (output.bytesWritten !== 2 || output.buffer !== 'ø') throw new Error('Invalid string write result');
const pending = file.write('f', 5, 'HEX');
try {
  await pending;
  throw new Error('Odd hex did not reject');
} catch (error) {
  if (!(error instanceof TypeError) || error.code !== 'ERR_INVALID_ARG_VALUE') throw error;
}
const last = await file.write('Z', 5, null);
if (last.bytesWritten !== 1 || last.buffer !== 'Z') throw new Error('Invalid recovery write result');
await file.close();

if (fs.readFileSync(path, 'utf8') !== 'AéøZ') throw new Error('Unexpected positioned string bytes');
