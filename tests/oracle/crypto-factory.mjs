// SPDX-License-Identifier: MIT
// Run under the locked Node Oracle. Only the private service calls are mocked.
import shared from '../fixtures/node-crypto/crypto.cjs';
import { readFileSync } from 'node:fs';
import { createHash as oracle } from 'node:crypto';
import { strict as assert } from 'node:assert';
import { runInNewContext } from 'node:vm';

const file = new URL('../../src/node_crypto.js', import.meta.url);
const factory = runInNewContext(readFileSync(file, 'utf8'));
let calls = 0;
const {createHash} = factory(
  () => oracle('sha256'),
  (h, bytes) => { ++calls; h.update(bytes); },
  h => Uint8Array.from(h.digest()).buffer,
  Buffer
);
const abc = createHash('SHA-256').update('a');
const view = new Uint8Array([0, 98, 99, 0]).subarray(1, 3);
assert.equal(abc.update(view), abc);
assert.equal(abc.digest('hex'), oracle('sha256').update('abc').digest('hex'));
assert.throws(() => abc.update(null), {code: 'ERR_CRYPTO_HASH_FINALIZED'});
assert.throws(() => createHash('sha512'), {code: 'ERR_QAPLET_UNSUPPORTED'});
assert.equal(calls, 2);
shared.exercise(createHash, 'TypeError');
const fault = new Error('provider failed');
const failed = factory(() => ({}), () => fault, () => assert.fail(), Buffer).createHash('sha256');
assert.throws(() => failed.update('x'), e => e === fault);
assert.throws(() => failed.digest(), {code: 'ERR_CRYPTO_HASH_FINALIZED'});
console.log('factory mock ok');
