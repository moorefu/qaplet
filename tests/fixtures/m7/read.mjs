// SPDX-License-Identifier: MIT
import {createHash} from 'node:crypto';
import {performance} from 'node:perf_hooks';
import process from 'node:process';
import {openResource} from 'qaplet:fs';
import {Buffer} from 'node:buffer';
import index from './index.mjs';

function check(ok, label) {
  if (!ok) throw new Error(label);
}
async function reject(pending, text) {
  try { await pending; }
  catch (error) { check(error.message.includes(text), error.message); return; }
  throw new Error('Missing rejection ' + text);
}
const log = record => console.log(JSON.stringify(record, (_, v) => typeof v === 'bigint' ? String(v) : v));
const now = () => performance.now();
const pause = async stage => {
  log({stage});
  await new Promise(resolve => setTimeout(resolve, 400));
};
const sha = bytes => createHash('sha256').update(bytes).digest('hex');

async function test() {
  const mode = process.argv[2];
  if (mode === 'launch') return log({launched: true});
  check(['read', 'abandon'].includes(mode), 'Select a measurement mode');
  await pause('before');
  const start = now();
  const positional = process.argv[3] === '--positional';
  const reader = await openResource(index, 'data', {positional});
  const openedMs = now() - start;
  const {info} = reader;
  check(typeof info.offset === 'bigint' && Object.isFrozen(info), 'Physical offset');
  if (mode === 'abandon') {
    await reader.read(0, 1);
    // Deliberate omission of close for the Runtime teardown case.
    throw new Error('Abandoned reader');
  }
  try {
    await pause('open');
    const t0 = now();
    const boundary = await reader.read(65535n, 2n);
    const firstMs = now() - t0;
    check(Buffer.isBuffer(boundary), 'Expected caller-owned Buffer');
    const protectedDigest = sha(boundary);
    const retained = (await reader.read(65534n, 4)).subarray(1, 3);
    const iter = reader.stream(0n, 262144n);
    const chunk = (await iter.next()).value;
    check(Buffer.isBuffer(chunk), 'Expected a Buffer from the contiguous path');
    const retainedBlock = chunk.subarray(65535, 65537);
    await iter.return();
    boundary[0] ^= 255;
    check(sha(await reader.read(65535, 2)) === protectedDigest, 'Aliased cache');
    await reject(reader.read(-1, 1), 'range');
    await reject(reader.read(-1n, 1), 'range');
    await reject(reader.read(0.25, 1), 'range');
    await reject(reader.read(2n ** 63n, 0), 'range');
    await reject(reader.read(1, 2n ** 64n), 'range');
    await reject(reader.stream(BigInt(info.size) + 1n).next(), 'range');
    await reject(openResource(index, 'data', {positional: 'yes'}), 'positional');
    await reject(openResource(index, 'data', {path: 'elsewhere'}), 'positional');
    const [entry] = index.entries;
    for (const changed of [{size: 2 ** 53}, {offset: Number(entry.offset)},
                            {offset: '0000000000065535'}, {headerBytes: 2 ** 31}, {hashes: []}]) {
      await reject(openResource({...index, entries: [{...entry, ...changed}]}, 'data'), 'index');
    }
    await reject(openResource({...index, entries: [entry, entry]}, 'data'), 'index');
    await reject(reader.read(0, info.block + 1), 'range');
    await reject(reader.read(info.size, 1), 'range');
    await reject(reader.read(Number.MAX_SAFE_INTEGER + 1, 0), 'range');
    check((await reader.read(info.size, 0)).length === 0, 'EOF');
    const crossings = [];
    for (const pos of [2 ** 32 - Number(info.offset), 2 ** 32]) {
      if (pos <= 0 || pos >= info.size) continue;
      const bytes = await reader.read(pos - 1, 2);
      crossings.push({start: pos - 1, absolute: Number(info.offset) + pos - 1, sha256: sha(bytes)});
    }
    const prior = reader.stats().readBytes;
    const hash = createHash('sha256');
    const t1 = now();
    for await (const chunk of reader.stream()) hash.update(chunk);
    const sequentialMs = now() - t1;
    const sequential = hash.digest('hex');
    const scanBytes = reader.stats().readBytes - prior;
    check(scanBytes === info.size, 'Incomplete scan');
    check(sequential === info.sha256, 'Sequential digest');
    const random = createHash('sha256');
    const t2 = now();
    let seed = 347;
    for (let i = 0; i < 64; i++) {
      seed = (1664525 * seed + 1013904223) >>> 0;
      random.update(await reader.read(seed % (info.size - 4095), 4096));
    }
    const randomMs = now() - t2;
    const randomDigest = random.digest('hex');
    const t3 = now();
    const a = reader.read(info.block - 1, 4096);
    const b = reader.read(info.size - 4096, 4096);
    const excess = reader.read(0, 8);
    await reject(excess, 'budget');
    const pair = (await Promise.all([a, b])).map(sha);
    const pairMs = now() - t3;
    const held = reader.stream(1);
    check(!(await held.next()).done, 'Missing stream chunk');
    await held.return();
    await reader.close();
    check(sha(retained) === protectedDigest && sha(retainedBlock) === protectedDigest, 'Lost Buffer on close');
    retainedBlock[0] ^= 255;
    check(sha(retained) === protectedDigest, 'Shared result storage');
    await reject(reader.read(0, 0), 'closed');
    const fresh = await openResource(index, 'data', {positional});
    const before = fresh.stats();
    check(before.windows === 0 && before.loaded === 0, 'Unexpected cache hit');
    const pending = fresh.read(65, 8);
    check(fresh.stats().active === 1, 'No pending request');
    const closing = fresh.close();
    await reject(fresh.read(0, 1), 'closed');
    const pendingHash = sha(await pending);
    await closing;
    check(closing === fresh.close(), 'Close was not idempotent');
    const after = fresh.stats();
    check(after.windows === 0 && after.active === 0 &&
          after.readBytes - before.readBytes === info.block, 'Missing underlying read');
    const stats = reader.stats();
    check(stats.windows === 0 && stats.active === 0 && stats.peak === 2, 'Retirement');
    await pause('closed');
    log({info, retainedBuffer: sha(retained), openedMs, firstMs, protectedDigest, sequentialMs, sequential, randomMs,
         randomDigest, pairMs, pair, stats, crossings, scanBytes, before, after, pendingHash});
  } finally {
    await reader.close();
  }
}

await test();
