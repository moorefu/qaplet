// SPDX-License-Identifier: MIT
import http from 'node:http';
import {Buffer} from 'node:buffer';
import {resourceUsage} from 'qaplet:runtime';

const check = (ok, label) => { if (!ok) throw Error(label); };
const delay = ms => new Promise(done => setTimeout(done, ms));
const before = resourceUsage();
const server = http.createServer((req, res) => {
  const tag = Number(req.url.slice(1));
  // Distinct offset views. Mutation after write must not change queued bytes.
  const source = Buffer.alloc(32768 + 17);
  for (let i = 0; i < 10; ++i) {
    source.fill(tag + i);
    res.write(source.subarray(11, 11 + 32768));
    source.fill(0);
  }
  res.end();
});
await new Promise((resolve, reject) => {
  server.on('error', reject);
  server.listen(0, '127.0.0.1', resolve);
});
const base = 'http://127.0.0.1:' + server.address().port + '/';
async function consume(tag) {
  const reader = (await fetch(base + tag, {timeout:4000})).body.getReader();
  const chunks = [];
  for (;;) {
    const result = await reader.read();
    if (result.done) break;
    chunks.push(result.value);
    if (chunks.length === 1) await delay(8);
  }
  reader.releaseLock();
  const rejected = reader.read();
  check(await rejected.then(() => false, e => e instanceof TypeError), 'released reader');
  return chunks;
}
try {
  const groups = await Promise.all([consume(11), consume(61)]);
  // Check after both transfers to catch scratch aliasing across turns and streams.
  for (const [i, chunks] of groups.entries()) {
    const bytes = Buffer.concat(chunks);
    check(bytes.length === 327680, 'length');
    for (let j = 0; j < bytes.length; ++j)
      if (bytes[j] !== 11 + 50 * i + (j >> 15)) throw Error('corrupt retained bytes');
  }
  const reader = (await fetch(base + 90, {timeout:4000})).body.getReader();
  check(!(await reader.read()).done, 'empty cancel input');
  await reader.cancel();
  check((await reader.read()).done, 'cancelled reader');
  reader.releaseLock();
} finally { await new Promise(resolve => server.close(resolve)); }
let after;
for (let i = 0; i < 300; ++i) {
  await delay(3);
  after = resourceUsage();
  if (after.networkSockets === before.networkSockets && after.socketQueuedBytes === before.socketQueuedBytes)
    break;
}
check(after.networkSockets === before.networkSockets &&
      after.socketQueuedBytes === before.socketQueuedBytes, 'socket ledger');
console.log('read ownership ok');
