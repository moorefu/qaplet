// SPDX-License-Identifier: MIT
import {onEvent} from 'qaplet:events';
import {openResource} from 'qaplet:fs';
import index from './asset-index.mjs';

const reader = await openResource(index, 'data');
const first = await reader.read(65535n, 2n);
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
    const signal = new AbortController();
    const request = reader.read(262144n, 2n, {signal: signal.signal});
    signal.abort('stop');
    const error = await request.catch(e => e);
    if (error.code !== 'ABORT_ERR' || error.cause !== 'stop' || reader.resourceUsage().active)
      throw new Error('Missing cancellation');
  } else if (action === 'continue') {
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
