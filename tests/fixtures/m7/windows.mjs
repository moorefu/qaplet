// SPDX-License-Identifier: MIT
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

async function exercise() {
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
