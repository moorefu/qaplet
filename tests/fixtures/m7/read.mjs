// SPDX-License-Identifier: MIT
import {createHash} from 'node:crypto';
import {performance} from 'node:perf_hooks';
import process from 'node:process';
import {openResource} from 'qaplet:fs';
import {existsSync, promises, readSync} from 'node:fs';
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
  const directory = process.argv.find(arg => arg.startsWith('--ack-dir='))?.slice(10);
  check(directory, 'Missing sample directory');
  log({stage});
  const start = now();
  while (!existsSync(directory + '/' + stage)) {
    check(now() - start < 15000, 'Unacknowledged sample: ' + stage);
    await new Promise(resolve => setTimeout(resolve, 10));
  }
};
const sha = bytes => createHash('sha256').update(bytes).digest('hex');

async function rejected(result, code) {
  try { await result; }
  catch (error) { check(error.code === code, error); return error; }
  throw new Error('Missing rejection ' + code);
}

// Isolate quota pressure from measurement. The private handle is observed only
// here, in this short-lived fixture. Fill the real pool before close submits.
async function pressure(positional) {
  const spare = await promises.open(index.external ? 'assets.qap' : process.execPath, 'r');
  const prototype = Object.getPrototypeOf(spare);
  const close = prototype.close;
  const slots = [];
  let work, fd;
  prototype.close = function () {
    fd = this.fd;
    work = Promise.all(Array.from({length: 128}, () => spare.stat()));
    return close.call(this);
  };
  async function verifyRetired() {
    slots.push((await work).length);
    try { readSync(fd, new Uint8Array(1), 0, 1, 0); }
    catch (error) { check(error.code === 'EBADF', error); return; }
    throw new Error('Resource descriptor still readable');
  }
  try {
    await pause('open');
    const reader = await openResource(index, 'data', {positional});
    const closing = reader.close();
    await rejected(closing, 'ERR_QAPLET_LIMIT');
    check(closing === reader.close(), 'Repeated close');
    await rejected(reader.read(0, 1), 'ERR_QAPLET_RESOURCE_CLOSED');
    await verifyRetired();
    const trailer = (index.trailer[0] === '0' ? '1' : '0') + index.trailer.slice(1);
    const rollback = await rejected(openResource({...index, trailer}, 'data', {positional}),
                                    'ERR_QAPLET_RESOURCE_INTEGRITY');
    check(rollback.cause?.code === 'ERR_QAPLET_LIMIT', 'Missing cleanup failure');
    await verifyRetired();

    const controller = new AbortController();
    const reason = new Error('Cancelled while opening');
    const opening = openResource(index, 'data', {positional, signal: controller.signal});
    controller.abort(reason);
    const aborted = await rejected(opening, 'ABORT_ERR');
    check(aborted.cause === reason, 'Lost abort reason');
    check(aborted.cleanupError?.code === 'ERR_QAPLET_LIMIT', 'Lost close failure');
    check(!aborted.cleanupError.cause, 'Fallback close failed');
    await verifyRetired();

    // Model an error reported after ownership transfer. A second close would
    // return EBADF and attach it to the sentinel as a spurious cleanup error.
    const sentinel = new Error('Post-submit failure');
    prototype.close = async function () {
      await close.call(this);
      check(this.fd === -1, 'Expected transfer');
      throw sentinel;
    };
    const accepted = await openResource(index, 'data', {positional});
    const failure = await accepted.close().catch(error => error);
    check(failure === sentinel && !failure.cause, 'OS close retried');
  } finally {
    prototype.close = close;
    await spare.close();
  }
  await pause('closed');
  log({slots, postSubmit: 'simulated'});
}

// Advance an actual AbortSignal at the final stream checkpoint, after the
// underlying read has retired. No timer or scheduling assumption is needed.
async function lateAbort(reader) {
  for (const [start, length] of [[0, reader.info.block], [1, 17]]) {
    const controller = new AbortController();
    const signal = controller.signal;
    const aborted = Object.getOwnPropertyDescriptor(Object.getPrototypeOf(signal), 'aborted').get;
    let started = false;
    Object.defineProperty(signal, 'aborted', {get() {
      if (reader.resourceUsage().active) started = true;
      else if (started && !aborted.call(signal)) controller.abort('before yield');
      return aborted.call(signal);
    }});
    const before = reader.resourceUsage().returnedBytes;
    const error = await rejected(reader.stream(start, length, {signal}).next(), 'ABORT_ERR');
    check(error.cause === 'before yield', 'Missed final delivery check');
    check(reader.resourceUsage().returnedBytes === before, 'Counted an undelivered stream chunk');
    const iter = reader.stream(start, length);
    try {
      const chunk = await iter.next();
      check(!chunk.done && chunk.value.length === length, 'Expected delivered bytes');
      check(reader.resourceUsage().returnedBytes === before + length, 'Incorrect delivery count');
    } finally { await iter.return(); }
  }
}

async function api(reader, positional) {
  await lateAbort(reader);
  const {info, size} = reader;
  check(reader.stat() === info && size === info.size && info.method === 'STORE', 'Opening metadata');
  check((await reader.readAt(BigInt(size), 128)).length === 0, 'Partial EOF');
  check((await reader.readAt(size - 1, 128n)).length === 1, 'Partial tail');
  await rejected(reader.readAt(BigInt(size) + 1n, 0), 'ERR_OUT_OF_RANGE');
  await rejected(reader.readAt(size, info.block + 1), 'ERR_OUT_OF_RANGE');
  await rejected(reader.readAt(2 ** 53, 0), 'ERR_OUT_OF_RANGE');
  await rejected(reader.readAt(0, 1, {signal: 0}), 'ERR_INVALID_ARG_TYPE');
  const cancel = new AbortController();
  const options = {signal: cancel.signal};
  const pending = reader.readAt(info.block, 16, options);
  check(reader.resourceUsage().inFlightBytes === 16, 'Missing reservation');
  cancel.abort('fixture');
  const error = await rejected(pending, 'ABORT_ERR');
  check(error.name === 'AbortError' && error.cause === 'fixture', 'Abort identity');
  await rejected(reader.read(0, 0, options), 'ABORT_ERR');
  await rejected(reader.stream(0, 1, options).next(), 'ABORT_ERR');
  await rejected(openResource(index, 'data', options), 'ABORT_ERR');
  const stop = new AbortController();
  const iter = reader.stream(1, info.block + 7, {signal: stop.signal});
  check(!(await iter.next()).done, 'Missing stream window');
  stop.abort();
  await rejected(iter.next(), 'ABORT_ERR');
  const other = await openResource(index, 'data', {positional});
  try {
    check(other.resourceUsage().cachedBytes === 0, 'Shared cache');
    check((await other.readAt(0, 1)).length === 1, 'Independent read');
  } finally {
    await other.close();
  }
  const stats = reader.resourceUsage();
  check(stats.cachedBytes <= stats.cacheBudget && stats.cacheBudget === 524288 &&
        stats.active === 0 && stats.inFlightBytes === 0 && !stats.closing &&
        Object.isFrozen(stats), 'Resource budget');
}

async function test() {
  const mode = process.argv[2];
  if (mode === 'launch') return log({launched: true});
  check(['read', 'abandon', 'pressure'].includes(mode), 'Select a measurement mode');
  await pause('before');
  const start = now();
  const positional = process.argv[3] === '--positional';
  if (mode === 'pressure') return pressure(positional);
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
    await api(reader, positional);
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
    let before, pendingHash, after;
    try {
      before = fresh.stats();
      check(before.windows === 0 && before.loaded === 0, 'Unexpected cache hit');
      const pending = fresh.read(65, 8);
      check(fresh.stats().active === 1, 'No pending request');
      const closing = fresh.close();
      await reject(fresh.read(0, 1), 'closed');
      pendingHash = sha(await pending);
      await closing;
      check(closing === fresh.close(), 'Close was not idempotent');
      after = fresh.stats();
      check(after.windows === 0 && after.active === 0 &&
            after.readBytes - before.readBytes === info.block, 'Missing underlying read');
    } finally {
      await fresh.close();
    }
    const stats = reader.resourceUsage();
    check(stats.closing && stats.cachedBytes === 0 && stats.inFlightBytes === 0, 'Release budget');
    check(stats.windows === 0 && stats.active === 0 && stats.peak === 2, 'Retirement');
    await pause('closed');
    log({info, retainedBuffer: sha(retained), openedMs, firstMs, protectedDigest, sequentialMs, sequential, randomMs,
         randomDigest, pairMs, pair, stats, crossings, scanBytes, before, after, pendingHash});
  } finally {
    await reader.close();
  }
}

await test();
