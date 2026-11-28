import { realpathSync, mkdirSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

mkdirSync('paths');
writeFileSync('paths/é.txt', 'seed');
const expected = resolve('paths/é.txt');
const link = pathToFileURL(expected);
if (realpathSync(link) !== expected) throw new Error('file URL was not resolved');
if (realpathSync('paths/../paths/é.txt') !== expected) throw new Error('relative path was not resolved');
if (realpathSync('') !== resolve()) throw new Error('empty path should resolve to the current directory');
const bytes = realpathSync(link, { encoding: 'buffer' });
if (!Buffer.isBuffer(bytes) || bytes.toString('utf8') !== expected) throw new Error('buffer encoding');
if (realpathSync(link, 'hex') !== Buffer.from(expected).toString('hex')) throw new Error('hex encoding');

let failure;
try { realpathSync('missing/leaf'); } catch (error) { failure = error; }
if (failure?.constructor !== Error || failure.code !== 'ENOENT' ||
    failure.syscall !== 'lstat' || failure.path !== resolve('missing')) throw failure ?? new Error('path exists');
