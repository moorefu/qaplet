// SPDX-License-Identifier: MIT
import { createReadStream, createWriteStream, readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { pipeline } from 'node:stream/promises';

const bytes = Buffer.from([110, 111, 100, 101, 32, 115, 111, 97, 107, 0, 98, 121, 116, 101, 115, 10]);
writeFileSync('input.bin', bytes);
await pipeline(createReadStream('input.bin', { highWaterMark: 128 }),
               createWriteStream('output.bin', { highWaterMark: 128 }));
if (!readFileSync('output.bin').equals(bytes)) throw new Error('binary stream round trip');
const path = resolve('missing.bin');
let fileError;
try {
  await pipeline(createReadStream(path, { highWaterMark: 128 }), createWriteStream('absent-output.bin'));
} catch (error) {
  fileError = error;
}
if (!(fileError instanceof Error) || fileError.code !== 'ENOENT' || fileError.path !== path ||
    fileError.syscall !== 'open' || fileError.errno !== (process.platform === 'win32' ? -4058 : -2)) {
  throw new Error('missing file error fields');
}
await new Promise(resolveTimer => setTimeout(resolveTimer, 1));
await new Promise((resolveWrite, reject) => {
  process.stdout.write('stdio\n', error => error ? reject(error) : resolveWrite());
});
process.on('beforeExit', code => {
  if (code !== 0) throw new Error('beforeExit code');
  writeFileSync('hooks.txt', 'beforeExit\n');
});
process.on('exit', code => {
  if (code !== 0 || readFileSync('hooks.txt', 'utf8') !== 'beforeExit\n') throw new Error('exit ordering');
  writeFileSync('hooks.txt', 'beforeExit\nexit\n');
});
