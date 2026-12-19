// SPDX-License-Identifier: MIT
import crypto, {createHash} from 'node:crypto';
import {createRequire, isBuiltin} from 'node:module';
import {Buffer} from 'node:buffer';
import {openSync, readSync, closeSync} from 'node:fs';
import bare from 'crypto';
if (import.meta.url.startsWith('file:')) check(createRequire(import.meta.url)('crypto') === crypto);
function check(value) { if (!value) throw Error('SHA-256 contract'); }
check(isBuiltin('crypto') && bare === crypto && createHash === crypto.createHash);
const abc = 'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad';
const h = createHash('SHA-256');
check(h.update('a') === h);
const span = new Uint8Array([9,98,99,9]);
h.update(span.subarray(1,3));
span.fill(0);
const bytes = h.digest();
check(Buffer.isBuffer(bytes) && bytes.toString('hex') === abc);
for (const call of [() => h.digest(), () => h.update('')]) {
  let error;
  try { call(); } catch(e) { error = e; }
  check(error?.code === 'ERR_CRYPTO_HASH_FINALIZED');
}
check(createHash('sha256').update('abc').digest('hex') === abc);
if (process.argv[2]) {
  const hash = createHash('sha256'), chunk = Buffer.alloc(65536);
  const fd = openSync(process.argv[2], 'r');
  let total = 0;
  try {
    for (;;) {
      const count = readSync(fd, chunk, 0, chunk.length, null);
      if (!count) break;
      hash.update(chunk.subarray(0, count));
      total += count;
    }
  } finally { closeSync(fd); }
  console.log(total, hash.digest('hex'));
} else console.log(abc);
