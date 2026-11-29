import fs, { ReadStream, WriteStream } from 'node:fs';
import { open } from 'node:fs/promises';

const file = new URL('./mode.txt', import.meta.url);
const writer = new WriteStream(file, { flags: 'wx', mode: 0o600, encoding: 'hex' });
if (writer.mode !== 0o600) throw new Error('File writer did not retain the requested mode');
const finished = new Promise((resolve, reject) => {
  writer.on('error', reject);
  writer.on('close', resolve);
});
writer.end('666f6f');
await finished;

const handle = await open(file, 'r+');
if (process.env.QAPLET_M3_29_POSIX_MODE === '1' && ((await handle.stat()).mode & 0o077) !== 0) {
  throw new Error('File writer did not use its restricted mode');
}
const positioned = handle.createWriteStream({ start: 1, flush: false });
await new Promise((resolve, reject) => {
  positioned.on('error', reject);
  positioned.on('close', resolve);
  positioned.end('A');
});
if (handle.fd !== -1) throw new Error('FileHandle writer retained its owned descriptor');
const reader = await open(file);
const direct = ReadStream({ ignored: true }, { fd: reader, start: 0, encoding: 'utf8' });
let text = '';
for await (const chunk of direct) text += chunk;
await reader.close();
if (text !== 'fAo' || fs.readFileSync(file, 'utf8') !== 'fAo' || !(direct instanceof ReadStream)) {
  throw new Error('File URL or FileHandle write/read factory differs');
}

const missing = ReadStream(new URL('./missing.txt', import.meta.url));
let seen;
await new Promise(resolve => {
  missing.on('error', error => { seen = error; });
  missing.on('close', resolve);
  missing.resume();
});
if (seen?.code !== 'ENOENT' || seen.syscall !== 'open' || typeof seen.errno !== 'number' ||
    !/[\\/]missing\.txt$/.test(seen.path) || Object.hasOwn(seen, 'dest')) {
  throw new Error('File stream did not preserve the OS path error fields');
}
fs.writeFileSync('error.txt', JSON.stringify([seen.code, seen.errno, seen.syscall]));
