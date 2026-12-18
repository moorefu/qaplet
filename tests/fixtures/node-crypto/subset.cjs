// SPDX-License-Identifier: MIT
// Qaplet-only restrictions. Node accepts more algorithms, encodings and detached views.
const crypto = require('node:crypto');
const {createHash} = crypto;
for (const key of ['start', 'append', 'finish', 'QapletHash']) {
  if (key in globalThis || key in crypto) throw Error('Exposed hash binding ' + key);
}
let privateLoaded = false;
try { require('qaplet:node-crypto'); privateLoaded = true; } catch {}
if (privateLoaded) throw Error('Exposed hash factory');

function rejects(call, code) {
  try { call(); } catch (e) {
    if (e instanceof TypeError && (code === undefined || e.code === code)) return;
    throw e;
  }
  throw Error('Expected TypeError ' + code);
}

const unsupported = 'ERR_QAPLET_UNSUPPORTED';
rejects(() => createHash(null), 'ERR_INVALID_ARG_TYPE');
rejects(() => createHash('sha512'), unsupported);
const hash = createHash('sha256').update('x');
rejects(() => hash.update('ff', 'hex'), unsupported);
rejects(() => hash.digest('base64'), unsupported);
const view = new Uint8Array([1, 2, 3]).subarray(1);
view.buffer.transfer();
rejects(() => hash.update(view));
if (Reflect.ownKeys(hash).length) throw Error('Exposed hash state');
if (hash.digest('hex') !== '2d711642b726b04401627ca9fbac32f5c8530fb1903cc4db02258717921a4881')
  throw Error('Rejected operation changed the hash');
rejects(() => hash.update('ff', 'hex'), 'ERR_CRYPTO_HASH_FINALIZED');
rejects(() => hash.digest('base64'), 'ERR_CRYPTO_HASH_FINALIZED');
console.log('sha256 subset');
