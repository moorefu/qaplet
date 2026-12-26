// SPDX-License-Identifier: MIT
import crypto, {createHash, randomBytes, randomFillSync} from 'node:crypto';
import {Buffer} from 'node:buffer';

function check(ok, label) { if (!ok) throw new Error(label); }
check(crypto.createHash === createHash && crypto.randomBytes === randomBytes &&
      crypto.randomFillSync === randomFillSync, 'named exports');

const proof = createHash('sha1').update('dGhlIHNhbXBsZSBub25jZQ==')
  .update('258EAFA5-E914-47DA-95CA-C5AB0DC85B11').digest('base64');
check(proof === 's3pPLMBiTxaQ9kYGzzhZRbK+xOo=', 'RFC 6455 accept');
const entity = Buffer.from('!hello qaplet!').subarray(1, 13);
const hash = createHash('SHA-1').update(entity, 'utf8');
entity.fill(0);
check(hash.digest('base64') === 'Hbr9TZcu9n9pCCJuPeTyA2PVDTQ=', 'entity snapshot');
check(createHash('sha1').digest('hex') === 'da39a3ee5e6b4b0d3255bfef95601890afd80709', 'empty');
const raw = createHash('sha1').update('abc').digest();
check(Buffer.isBuffer(raw) && raw.toString('hex') === 'a9993e364706816aba3e25717850c26c9cd0d89d',
      'raw digest');
let finalized = false;
try { hash.update('x'); } catch (e) { finalized = e.code === 'ERR_CRYPTO_HASH_FINALIZED'; }
check(finalized, 'finalized');

const nonce = randomBytes(16);
check(Buffer.isBuffer(nonce) && nonce.toString('base64').length === 24, 'nonce');
check(randomBytes(0).length === 0 && randomBytes(4096).length === 4096, 'byte bounds');
const pool = Buffer.alloc(8192);
check(randomFillSync(pool, 0, 8192) === pool, 'pool identity');
check(pool.subarray(0, 4096).some(Boolean) && pool.subarray(4096).some(Boolean), 'both blocks');
const bytes = new Uint8Array(4101);
const view = bytes.subarray(1, 4100);
check(randomFillSync(view, 1, 4097) === view, 'view identity');
check(bytes[0] === 0 && bytes[1] === 0 && bytes[4099] === 0 && bytes[4100] === 0 &&
      view.some(Boolean), 'view bounds');
check(randomFillSync(view, view.length) === view, 'empty tail');
check(randomFillSync(view) === view, 'whole view');
console.log('legacy hash and random fill passed');
