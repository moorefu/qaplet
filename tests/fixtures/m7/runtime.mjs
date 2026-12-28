// SPDX-License-Identifier: MIT
import {onEvent} from 'qaplet:events';
import {openResource} from 'qaplet:fs';
import index from './asset-index.mjs';
import {referenceDownload} from './reference.mjs';

const reader = await openResource(index, 'data');
const first = await reader.read(65535n, 2n);
// Suspend a real reference download at its first pull in both Runtimes.
const download = referenceDownload(reader);
const firstClient = new AbortController();
const unused = download.response(firstClient.signal).body.getReader();
firstClient.abort();
unused.cancel();
unused.releaseLock();
if (download.stats().busy || download.stats().stopped !== 1 || !(await unused.read()).done)
  throw Error('Disconnect before first pull retained a download');
const client = new AbortController();
const body = download.response(client.signal).body.getReader();
const chunk = await body.read();
if (chunk.done || chunk.value.length !== 65536 || chunk.value[65535] !== 255 ||
    !download.stats().busy || download.response(client.signal).status !== 409)
  throw new Error('Unbounded download');
const action = await new Promise(resolve => onEvent(({payload}) => resolve(String.fromCharCode(...payload))));
if (first[0] !== 255 || first[1] !== 0 || reader.resourceUsage().windows !== 1)
  throw new Error('Lost reader state');

if (action === 'abandon') throw new Error('Abandoned resource');
if (action === 'exhaust') {
  // A real request above the configured 12 MiB engine budget.
  globalThis.hold = new Uint8Array(16 * 1024 * 1024);
  throw new Error('Heap limit did not fire');
}
try {
  if (action === 'cancel') {
    first.fill(0);
    chunk.value.fill(0);
    const pending = body.read();
    client.abort();
    body.cancel();
    body.releaseLock();
    if (!download.stats().busy || download.response(new AbortController().signal).status !== 409)
      throw Error('A pending read lost its download slot');
    await pending.catch(error => { if (error.code !== 'ABORT_ERR') throw error; });
    if (download.stats().busy || download.stats().stopped !== 2) throw Error('Download did not retire');
    const signal = new AbortController();
    const request = reader.read(262144n, 2n, {signal: signal.signal});
    signal.abort('stop');
    const error = await request.catch(e => e);
    if (error.code !== 'ABORT_ERR' || error.cause !== 'stop' || reader.resourceUsage().active)
      throw new Error('Missing cancellation');
  } else if (action === 'continue') {
    const next = await body.read();
    if (next.done || chunk.value[65535] !== 255 || next.value[0] !== 0 || next.value[65535] !== 255 ||
        download.stats().sent !== 131072 || download.stats().stopped !== 1)
      throw Error('Lost peer download');
    body.cancel();
    body.releaseLock();
    const cached = await reader.read(65535n, 2n);
    const fresh = await reader.read(262399n, 2n);
    if (cached[0] !== 255 || fresh[0] !== 255 || fresh[1] !== 0 ||
        reader.resourceUsage().windows !== 2) throw new Error('State shared across runtimes');
  } else throw new Error('Unexpected host action');
} finally {
  await reader.close();
}
if (first[0] !== (action === 'continue' ? 255 : 0) || reader.resourceUsage().cachedBytes)
  throw new Error('Invalid retained buffer or cache');
