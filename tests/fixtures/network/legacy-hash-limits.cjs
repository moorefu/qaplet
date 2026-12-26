// SPDX-License-Identifier: MIT
// Network limits beyond the shared Node oracle.
const {createHash, randomBytes, randomFillSync} = require('crypto');
function rejects(call, kind) {
  try { call(); } catch (e) {
    if (e instanceof kind) return;
    throw e;
  }
  throw new Error('Expected ' + kind.name);
}
rejects(() => createHash('md5'), TypeError);
rejects(() => createHash('sha1', {}), TypeError);
const digest = createHash('sha1').update('abc');
rejects(() => digest.digest('base64url'), TypeError);
if (digest.digest('base64') !== 'qZk+NkcGgWq6PiVxeFDCbJzQ2J0=') throw Error('hash consumed');
rejects(() => randomBytes(4097), RangeError);
rejects(() => randomBytes(1, () => {}), TypeError);
const target = new Uint8Array(8193);
for (const [offset, size] of [[0, 8193], [2, 8192], [-1, 1], [1, -1], [0.5, 1], [0, NaN]])
  rejects(() => randomFillSync(target, offset, size), RangeError);
rejects(() => randomFillSync(target, '0'), TypeError);
rejects(() => randomFillSync(new Uint16Array(2)), TypeError);
rejects(() => randomFillSync(target, 0, 1, () => {}), TypeError);
if (target.some(Boolean)) throw Error('rejected fill wrote bytes');
console.log('legacy hash limits passed');
