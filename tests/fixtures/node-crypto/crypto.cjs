// SPDX-License-Identifier: MIT
// Keep this local namesake distinct from both builtin specifiers in QJB.
const {openSync, closeSync, readSync, writeFileSync, unlinkSync} = require('node:fs');
const {Buffer} = require('node:buffer');
const builtin = require('crypto');

function fileDigest() {
  const path = 'sha256-' + process.pid + '.bin';
  const chunk = Buffer.alloc(66);
  const hash = builtin.createHash('sha256');
  const fd = openSync(path, 'wx+');
  try {
    for (let i = 0; i < 257; i += 64) {
      const length = Math.min(64, 257 - i);
      for (let j = 0; j < length; j++) chunk[j] = i + j;
      writeFileSync(fd, chunk.subarray(0, length));
    }
    let total = 0;
    for (;;) {
      chunk.fill(0xff);
      const n = readSync(fd, chunk, 1, 64, total);
      if (!n) break;
      hash.update(chunk.subarray(1, 1 + n));
      total += n;
    }
    if (total !== 257) throw Error('Unexpected file length ' + total);
    return hash.digest('hex');
  } finally {
    try { closeSync(fd); } finally { unlinkSync(path); }
  }
}

function exercise(createHash, expectedError) {
  function check(ok, label) {
    if (!ok) throw Error('SHA-256 ' + label);
  }

  // Node v24.21.0, input byte i = i mod 256. Exercise both sides of SHA-256 padding.
  const vectors = [
    [0,  'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'],
    [55, '463eb28e72f82e0a96c0a4cc53690c571281131f672aa229e0d45ae59b598b59'],
    [56, 'da2ae4d6b36748f2a318f23e7ab1dfdf45acdc9d049bd80e59de82a60895f562'],
    [63, '29af2686fd53374a36b0846694cc342177e428d1647515f078784d69cdb9e488'],
    [64, 'fdeab9acf3710362bd2658cdc9a29e8f9c757fcf9811603a8c447cd1d9151108'],
    [65, '4bfd2c8b6f1eec7a2afeb48b934ee4b2694182027e6d0fc075074f2fabb31781'],
  ];
  for (const [n, expected] of vectors) {
    const bytes = Uint8Array.from({length: n}, (_, i) => i);
    const split = createHash('sha256');
    for (let i = 0; i < n; i++) split.update(bytes.subarray(i, i + 1));
    const whole = createHash('sha256').update(bytes).update(bytes.subarray(n));
    check(whole.digest('hex') === expected, 'whole ' + n);
    const result = split.digest();
    check(Buffer.isBuffer(result) && result.length === 32 && result.toString('hex') === expected,
          'split ' + n);
  }

  function errorOf(call, code) {
    try { call(); } catch (e) {
      check(Object.prototype.toString.call(e) === '[object Error]' && e.code === code, 'expected ' + code + ', got ' + e);
      return e.name;
    }
    throw Error('Expected ' + code);
  }

  const text = createHash('sha256').update('中文', 'utf8');
  const other = createHash('sha256').update('x');
  check(errorOf(() => text.update(null), 'ERR_INVALID_ARG_TYPE') === 'TypeError', 'input type');
  const result = other.digest();
  text.update('\0🌍', 'utf-8');
  check(text.digest('hex') === 'f322d705e51af4bb485031839bf69cd4012f3343eb3b73a8db411ad46b6057f3',
        'UTF-8 after rejected update');
  check(result.toString('hex') === '2d711642b726b04401627ca9fbac32f5c8530fb1903cc4db02258717921a4881',
        'independent digest');
  const code = 'ERR_CRYPTO_HASH_FINALIZED';
  const updateError = errorOf(() => text.update(null), code);
  const digestError = errorOf(() => text.digest('hex'), code);
  check(updateError === expectedError && digestError === expectedError, 'terminal error class');
  return [updateError, digestError];
}

module.exports = {exercise, builtin, prefixed: require('node:crypto'), fileDigest};
