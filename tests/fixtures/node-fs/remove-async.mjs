import fs, { rm } from 'node:fs';
import promises from 'node:fs/promises';
import { pathToFileURL } from 'node:url';
import { resolve } from 'node:path';

fs.mkdirSync('remove/a', { recursive: true });
fs.writeFileSync('remove/a/item', 'seed');
await new Promise((accept, reject) => rm(pathToFileURL(resolve('remove/a/item')), error => error ? reject(error) : accept()));
if (fs.existsSync('remove/a/item')) throw new Error('callback did not remove the file');
await promises.rm('remove/a/item', { force: true });
let error;
try { await promises.rm('remove/a/item'); } catch (failure) { error = failure; }
if (error?.code !== 'ENOENT' || error.syscall !== 'lstat') throw error ?? new Error('missing file succeeded');
if (process.platform !== 'win32') {
  await promises.rm('remove', { recursive: true });
  if (fs.existsSync('remove')) throw new Error('recursive removal left the directory');
}
