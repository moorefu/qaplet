// SPDX-License-Identifier: MIT
import {promises} from 'node:fs';
import process from 'node:process';
import {openResource} from 'qaplet:fs';
import index from './asset-index.mjs';

const positional = process.argv.includes('positional');
const open = () => openResource(index, 'data', {positional});
const check = (ok, detail) => { if (!ok) throw Error(detail); };
const eq = (bytes, start, length) =>
  bytes.length === length && bytes.every((byte, i) => byte === ((start + i) & 255));

async function release(reader) {
  const closing = reader.close();
  check(reader.close() === closing, 'Non-idempotent close');
  await closing;
  const u = reader.resourceUsage();
  check(!u.active && !u.cachedBytes && !u.inFlightBytes && u.closing, 'Incomplete release');
}

// A mutable global may synchronously call close again before the first
// invocation gets to the FileHandle. Count real releases, even on failure.
async function closeWithReentry(methods) {
  const reader = await open();
  const {resolve} = Promise;
  const {close} = methods;
  let nested, wasClosing, releases = 0;
  methods.close = function () {
    releases++;
    return close.call(this);
  };
  Promise.resolve = function (value) {
    Promise.resolve = resolve;
    wasClosing = reader.resourceUsage().closing;
    nested = reader.close();
    return resolve.call(this, value);
  };
  try {
    const closing = reader.close();
    Promise.resolve = resolve;
    const repeat = reader.close();
    await Promise.allSettled([closing, nested, repeat]);
    const identical = closing === repeat && (!nested || nested === closing);
    check(wasClosing !== false && identical && releases === 1,
      JSON.stringify({wasClosing, identical, releases}));
    await closing;
  } finally {
    Promise.resolve = resolve;
    methods.close = close;
  }
}

async function releaseOnThrow(methods) {
  const {max} = Math;
  const {clear} = Map.prototype;
  const {close} = methods;
  const leaks = [];
  for (const point of ['bytes', 'peak', 'clear']) {
    const file = await open();
    await file.read(0, 1);
    const sentinel = Error(point);
    let calls = 0, releases = 0;
    methods.close = function () {
      releases++;
      return close.call(this);
    };
    try {
      if (point === 'clear') {
        Map.prototype.clear = function () { throw sentinel; };
      } else {
        Math.max = function (...args) {
          if (++calls === (point === 'bytes' ? 1 : 2)) throw sentinel;
          return max(...args);
        };
        const result = await file.read(0, 1).catch(error => error);
        check(result === sentinel, 'Missing injected failure');
        Math.max = max;
      }
      const usage = file.resourceUsage();
      if (usage.active || usage.inFlightBytes) {
        leaks.push(point + ': active=' + usage.active + ', bytes=' + usage.inFlightBytes);
        continue;
      }
      const closing = file.close();
      await closing.catch(error => check(error === sentinel, error));
      check(closing === file.close(), 'Changed close identity');
      if (releases !== 1 || file.resourceUsage().cachedBytes)
        leaks.push(point + ': releases=' + releases + ', cached=' + file.resourceUsage().cachedBytes);
    } finally {
      Math.max = max;
      Map.prototype.clear = clear;
      methods.close = close;
    }
  }
  check(!leaks.length, leaks.join(' / '));
}

// A FileHandle method can synchronously call back into its owner. Exercise
// a real close and a one-byte physical transfer, replacing only the timing.
async function boundaries() {
  const probe = await promises.open('assets.qap', 'r');
  const methods = Object.getPrototypeOf(probe);
  const {read, close} = methods;
  await probe.close();
  await releaseOnThrow(methods);
  await closeWithReentry(methods);
  const reader = await open();
  let nested, attempt, calls = 0, state;
  methods.close = function () {
    if (++calls === 1) {
      state = reader.resourceUsage().closing;
      nested = reader.close();
      attempt = reader.readAt(0, 0).catch(error => error);
    }
    return close.call(this);
  };
  try {
    const closing = reader.close();
    await closing;
    check(state && closing === nested && calls === 1, 'Unpublished close');
    check((await attempt).code === 'ERR_QAPLET_RESOURCE_CLOSED', 'Admission while closing');
  } finally { methods.close = close; }

  for (const mode of ['open', 'window', 'stream']) {
    const current = mode === 'open' ? undefined : await open();
    const control = new AbortController();
    const options = {signal: control.signal, positional};
    let n = 0;
    methods.read = async function (buffer, offset, length, position) {
      if (++n > 1) return {bytesRead: 0, buffer};
      const short = await read.call(this, buffer, offset, 1, position);
      check(short.bytesRead === 1 && length > 1, 'Expected a short transfer');
      control.abort(mode);
      return short;
    };
    try {
      const op = mode === 'open' ? openResource(index, 'data', options) :
        mode === 'window' ? current.readAt(0, 1, {signal: control.signal}) :
        current.stream(0, 262144, {signal: control.signal}).next();
      const error = await op.catch(e => e);
      check(n === 1 && error.code === 'ABORT_ERR' && error.cause === mode, 'Lost abort at ' + mode);
      if (current) {
        const u = current.resourceUsage();
        check(!u.returnedBytes && !u.inFlightBytes && !u.active && !u.cachedBytes, 'Partial delivery');
      }
    } finally {
      methods.read = read;
      if (current) await release(current);
    }
  }
}

async function exercise() {
  await boundaries();
  const first = await open();
  let second;
  try {
    second = await open();
    const retained = await first.readAt(65535n, 3);
    check(first.stat().offset === 65536n && first.size === 1048832, 'Bad metadata');
    check(!second.resourceUsage().loaded, 'Reader cache shared');
    for (const offset of [65535, 131071, 262143, 1048575]) {
      const bytes = await second.read(BigInt(offset), 4n);
      check(eq(bytes, offset, 4), 'Boundary copy');
    }
    check(eq(await second.readAt(second.size - 1, 128), second.size - 1, 1), 'Short logical read');
    check(!(await second.readAt(second.size, 1)).length, 'EOF');
    await release(first);
    check(eq(retained, 65535, 3), 'Retained copy changed');
    check(eq(await second.readAt(0, 16), 0, 16), 'Foreign close');
    return {readers: 2, backend: second.info.backend, usage: second.resourceUsage()};
  } finally {
    await Promise.all([release(first), second && release(second)]);
  }
}

async function corrupt() {
  let rejections = 0;
  for (let pass = 0; pass < 32; ++pass) {
    const reader = await open();
    try {
      try {
        if (pass % 2) await reader.stream().next();
        else await reader.readAt(262143n, 2);
        throw Error('Corrupt block escaped');
      } catch (error) {
        check(error.code === 'ERR_QAPLET_RESOURCE_INTEGRITY', error);
        const u = reader.resourceUsage();
        check(!u.inFlightBytes && !u.active && !u.returnedBytes, 'Failed delivery charged');
        rejections++;
      }
    } finally { await release(reader); }
  }
  return {rejections};
}

const result = process.argv.includes('corrupt') ? await corrupt() : await exercise();
console.log(JSON.stringify({...result, recovered: true}));
