import fs from 'node:fs';
import { capture } from 'host:files';

fs.mkdirSync('before');
fs.mkdirSync('after');
fs.writeFileSync('before/file', 'abc');
fs.writeFileSync('after/file', 'later');
process.chdir('before');

const accepted = new Promise((resolve, reject) => fs.stat('file', (error, value) => {
  if (error) reject(error);
  else { capture(2); resolve(value); }
}));
process.chdir('../after');
capture(1);
let returned = false;
const refused = new Promise(resolve => fs.stat('file', error => {
  if (!returned) throw new Error('synchronous quota callback');
  resolve(error);
}));
returned = true;
const failure = await refused;
if (failure?.constructor !== RangeError || failure.code !== 'ERR_QAPLET_LIMIT') throw failure ?? new Error('operation admitted');
if ((await accepted).size !== 3) throw new Error('path did not capture the submission cwd');
if ((await fs.promises.stat('file')).size !== 5) throw new Error('operation capacity did not recover');
capture(3);
