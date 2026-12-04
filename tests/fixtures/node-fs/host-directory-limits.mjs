import fs from 'node:fs';
import { capture } from 'host:files';

function rejection(operation) {
  try { operation(); }
  catch (error) {
    if (error.constructor === RangeError && error.code === 'ERR_QAPLET_LIMIT') return;
    throw error;
  }
  throw new Error('Expected the directory resource limit');
}

fs.mkdirSync('items');
fs.mkdirSync('names');
fs.writeFileSync('items/a', '');
fs.writeFileSync('items/b', '');
fs.writeFileSync('items/c', '');
fs.writeFileSync('names/abcde', '');
rejection(() => fs.readdirSync('items'));
rejection(() => fs.readdirSync('names', { encoding: 'buffer', withFileTypes: true }));
capture(1);
fs.unlinkSync('items/c');
fs.unlinkSync('names/abcde');
fs.writeFileSync('names/abcd', '');
if (fs.readdirSync('items').join(',') !== 'a,b') throw new Error('entry budget did not recover');
if (fs.readdirSync('names')[0] !== 'abcd') throw new Error('name budget did not recover');

const fd = fs.openSync('names/abcd');
rejection(() => fs.readdirSync('names'));
capture(2);
fs.closeSync(fd);
if (fs.readdirSync('names')[0] !== 'abcd') throw new Error('descriptor budget did not recover');
capture(3);
