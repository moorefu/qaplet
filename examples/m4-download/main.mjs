// SPDX-License-Identifier: MIT
// Run inside a private staging directory. Consume the output only on exit 0.
import {readFileSync, openSync, writeSync, closeSync, unlinkSync, fsyncSync} from 'node:fs';
import {createHash} from 'node:crypto';
import process from 'node:process';

async function download(url, caPath, dest, sha256, sha512) {
  if (new URL(url).protocol !== 'https:' || !/^[0-9a-f]{64}$/.test(sha256) ||
      (sha512 !== undefined && !/^[0-9a-f]{128}$/.test(sha512)))
    throw new Error('Expected HTTPS URL, trusted CA path, fresh filename, SHA256 [SHA512]');
  const a = createHash('sha256'), b = createHash('sha512');
  const response = await fetch(url, {
    ca: readFileSync(caPath, 'utf8'), timeout: 60000, redirect: 'error',
    headers: {'accept-encoding':'identity'}, maxBodySize: 256 * 1024 * 1024
  });
  let count = 0, created = false, verified = false;
  try {
    if (response.status !== 200 || response.headers.has('content-encoding'))
      throw new Error('Expected an unencoded 200 response');
    const fd = openSync(dest, 'wx', 0o600);
    created = true;
    try {
      for await (const data of response.body) {
        a.update(data);
        b.update(data);
        for (let off = 0; off < data.length;) {
          const n = writeSync(fd, data, off, data.length - off, null);
          if (n <= 0) throw new Error('Short write');
          off += n;
        }
        count += data.length;
      }
      const x = a.digest('hex'), y = b.digest('hex');
      if (x !== sha256 || (sha512 !== undefined && y !== sha512))
        throw new Error('Digest mismatch');
      fsyncSync(fd);
      console.log(JSON.stringify({bytes:count, sha256:x, sha512:y}));
    } finally { closeSync(fd); }
    verified = true;
  } finally {
    if (created && !verified) unlinkSync(dest);
    if (!response.bodyUsed) await response.body?.cancel();
  }
}

try { await download(...process.argv.slice(2)); }
catch (e) { console.error(String(e)); process.exitCode = 1; }
