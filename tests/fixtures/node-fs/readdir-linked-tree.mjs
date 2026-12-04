import fs from 'node:fs';
import { join } from 'node:path';

function verify(list) {
  if (list.slice().sort().join(',') !== ['link', join('link', 'keep')].sort().join(',')) {
    throw new Error('recursive names through a directory link');
  }
}

verify(fs.readdirSync('tree', { recursive: true }));
verify(await fs.promises.readdir('tree', { recursive: true }));
const entries = await new Promise((accept, reject) => {
  fs.readdir('tree', { recursive: true, withFileTypes: true }, (error, value) => error ? reject(error) : accept(value));
});
const link = entries.find(entry => entry.name === 'link');
const child = entries.find(entry => entry.name === 'keep');
if (!link?.isSymbolicLink() || !child?.isFile() || child.parentPath !== join('tree', 'link')) {
  throw new Error('recursive Dirent identity through a directory link');
}
