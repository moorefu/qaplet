import fs from 'node:fs';
import { capture } from 'host:files';

function limit(operation) {
  try { operation(); }
  catch (error) {
    if (error.constructor === RangeError && error.code === 'ERR_QAPLET_LIMIT') return;
    throw error;
  }
  throw new Error('Expected a traversal limit');
}

fs.mkdirSync('wide');
for (let i = 0; i < 6; ++i) fs.writeFileSync(`wide/item${i}`, '');
limit(() => fs.readdirSync('wide', { recursive: true }));
if (process.platform !== 'win32') {
  limit(() => fs.rmSync('wide', { recursive: true }));
  const surviving = fs.readdirSync('wide').length;
  if (surviving <= 0 || surviving >= 6) throw new Error('removal did not retain its actual partial effects');
}
fs.mkdirSync('deep');
fs.mkdirSync('deep/one');
fs.mkdirSync('deep/one/two');
limit(() => fs.readdirSync('deep', { recursive: true }));
limit(() => fs.mkdirSync('unmade/middle/deepest', { recursive: true }));
if (fs.existsSync('unmade')) throw new Error('unadmitted directory created');
capture(1);
