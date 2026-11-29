import fs, { readdir, readdirSync } from 'node:fs';
import { join } from 'node:path';

fs.mkdirSync('walk/a/inside', { recursive: true });
fs.mkdirSync('walk/b', { recursive: true });
fs.writeFileSync('walk/a/inside/note', 'seed');
fs.writeFileSync('walk/b/two', 'seed');
const expected = ['a', 'b', join('a', 'inside'), join('a', 'inside', 'note'), join('b', 'two')].sort().join(',');
if (readdirSync('walk', { recursive: true }).sort().join(',') !== expected) throw new Error('recursive synchronous names');
const entries = await new Promise((accept, reject) => {
  readdir('walk', { recursive: true, withFileTypes: true }, (error, value) => error ? reject(error) : accept(value));
});
const note = entries.find(entry => entry.name === 'note');
if (!note?.isFile() || note.parentPath !== join('walk', 'a', 'inside')) throw new Error('recursive Dirent');
if ((await fs.promises.readdir('walk', { recursive: true })).sort().join(',') !== expected) throw new Error('recursive Promise names');
