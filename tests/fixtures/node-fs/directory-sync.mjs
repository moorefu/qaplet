import fs, { Dirent, readdirSync } from 'node:fs';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

function equal(actual, expected) {
  if (!Object.is(actual, expected)) throw new Error(`${actual} !== ${expected}`);
}

fs.mkdirSync('listing');
fs.mkdirSync('listing/dir');
fs.writeFileSync('listing/é.txt', 'file');
equal(fs.readdirSync, readdirSync);
equal(fs.Dirent, Dirent);
equal(readdirSync(pathToFileURL(resolve('listing'))).sort().join(','), 'dir,é.txt');
equal(readdirSync('listing', 'hex').sort().join(','), '646972,c3a92e747874');
const names = readdirSync('listing', { encoding: 'buffer' });
equal(names.every(value => Buffer.isBuffer(value)), true);
equal(names.map(value => value.toString()).sort().join(','), 'dir,é.txt');

const entries = readdirSync('listing', { withFileTypes: true });
equal(entries.every(entry => entry instanceof Dirent), true);
const directory = entries.find(entry => entry.name === 'dir');
equal(directory.parentPath, 'listing');
equal(directory.isDirectory(), true);
equal(directory.isFile(), false);
const file = entries.find(entry => entry.name === 'é.txt');
equal(file.isDirectory(), false);
equal(file.isFile(), true);
equal(file.isSymbolicLink(), false);

let failure;
try { readdirSync('listing/missing'); } catch (error) { failure = error; }
equal(failure?.code, 'ENOENT');
equal(failure.syscall, 'scandir');
equal(failure.path, process.platform === 'win32' ? resolve('listing/missing') : 'listing/missing');
