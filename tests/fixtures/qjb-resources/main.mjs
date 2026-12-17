// SPDX-License-Identifier: MIT
import { open, unlink, readFile as callbackRead, lstatSync, readFileSync, readdirSync, writeFileSync, existsSync, statSync } from 'node:fs';
import { readFile, readdir, lstat, stat, writeFile } from 'node:fs/promises';
import { URL } from 'node:url';

const dir = new URL('./assets/', import.meta.url);
const resource = name => new URL(name, dir);
function check(value, label) {
  if (!value) throw new Error(label);
}
const text = resource('hello%20world.txt');
const bin = resource('payload.bin');
const body = readFileSync(text, 'utf8');
check(body === 'Hello {{name}}!\n', 'template');
check(await readFile(text.href, 'utf8') === body, 'async');
const bytes = await readFile(bin);
check(bytes.toString('hex') === '00ff8041', 'binary');
bytes[0] = 7;
check(readFileSync(bin)[0] === 0, 'immutable');
const names = readdirSync(dir).sort();
check(names.join('|') === 'hello world.txt|nested|payload.bin', 'names');
const entries = await readdir(dir.href, { withFileTypes: true });
check(entries.length === 3 && entries.some(e => e.name === 'nested' && e.isDirectory()), 'directory');
check(statSync(dir).isDirectory() && (await stat(text)).isFile(), 'stat');
check(existsSync(bin) && !existsSync(resource('absent')), 'exists');
check(readFileSync(resource('nested/a.txt'), 'utf8') === 'alpha', 'nested');
const sentinel = Object.assign(new Error('getter'), { code: 'EROFS' });
let thrown;
try {
  callbackRead('ordinary.txt', { get encoding() { throw sentinel; } }, () => { throw sentinel; });
} catch (error) { thrown = error; }
check(thrown === sentinel, 'getter error identity');
let signalReads = 0;
const signal = { get aborted() { ++signalReads; throw sentinel; } };
for (const start of [
  cb => callbackRead(text, {flag: 'r+', signal}, cb),
  cb => open(text, 'w', cb),
  cb => unlink(text, cb),
  cb => callbackRead(text, {flag: 'r+'}, cb),
]) await new Promise((resolve, reject) => {
  let returned = false;
  start(error => {
    if (!returned || error?.code !== 'EROFS') reject(new Error('callback EROFS'));
    else resolve();
  });
  returned = true;
});
check(!signalReads, 'write rejection must precede signal access');
for (const lookup of [lstat, lstatSync]) {
  let ok = false;
  try { await lookup(resource('missing')); }
  catch (error) { ok = error.code === 'ENOENT' && error.syscall === 'lstat'; }
  check(ok, 'missing lstat');
}
for (const [code, action] of [
  ['ENOTDIR', () => statSync(resource('payload.bin/child'))],
  ['ERR_QAPLET_LIMIT', () => readFileSync(dir.href + '字'.repeat(65536))],
  ['ERR_QAPLET_LIMIT', () => writeFileSync(dir.href + '字'.repeat(16384), 'no')],
  ['EROFS', () => writeFileSync(text, 'no')],
  ['EROFS', () => writeFile(text, 'no')],
  ['EROFS', () => readFileSync(text, { flag: 'r+' })],
  ['ENOENT', () => readFile(resource('absent'))],
  ['EISDIR', () => readFileSync(dir)],
  ['ENOTDIR', () => readdir(bin)],
  ['EINVAL', () => readFileSync(dir.href + '%2Fetc')],
  ['EINVAL', () => readFileSync(dir.href + '../main.mjs')],
  ['EINVAL', () => readFileSync('qjb://0000000000000002/app/assets/payload.bin')]
]) {
  let got;
  try { await action(); } catch (e) { got = e.code; }
  check(got === code, 'expected ' + code + ', got ' + got);
}
writeFileSync('result.txt', body.replace('{{name}}', 'Qaplet'));
console.log('QJB resources OK');
