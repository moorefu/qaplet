import fs, { readdir, realpath } from 'node:fs';
import promises from 'node:fs/promises';
import { pathToFileURL } from 'node:url';
import { resolve } from 'node:path';

fs.mkdirSync('async-list');
fs.writeFileSync('async-list/é.txt', 'file');
const directoryURL = pathToFileURL(resolve('async-list'));
const entries = await new Promise((resolve, reject) => readdir(directoryURL, { withFileTypes: true }, (error, value) => {
  if (error) reject(error);
  else resolve(value);
}));
if (entries.length !== 1 || !entries[0].isFile() || entries[0].name !== 'é.txt') throw new Error('directory entries');
const encoded = await promises.readdir('async-list', 'buffer');
if (encoded.length !== 1 || !Buffer.isBuffer(encoded[0]) || encoded[0].toString() !== 'é.txt') throw new Error('directory encoding');

const canonical = await new Promise((resolve, reject) => realpath('async-list/../async-list/é.txt', (error, value) => {
  if (error) reject(error);
  else resolve(value);
}));
if (canonical !== resolve('async-list/é.txt')) throw new Error('canonical path');
if (await promises.realpath('async-list/é.txt', 'hex') !== Buffer.from(canonical).toString('hex')) throw new Error('canonical encoding');
let error;
try { await promises.readdir('absent'); } catch (failure) { error = failure; }
if (error?.code !== 'ENOENT' || error.syscall !== 'scandir') throw error ?? new Error('missing directory');
