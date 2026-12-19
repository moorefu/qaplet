// SPDX-License-Identifier: MIT
// Qaplet-specific delivery barrier. Node's asynchronous zlib can close
// before callbacks. The portable differential checks ordering separately.
import {createDeflateRaw} from 'node:zlib';
import {strictEqual} from 'node:assert/strict';

// A one-byte write yields a single native step and then iterator done.
const perTurn = 8 / 2;
for (const count of [perTurn, 4 * perTurn]) {
  const codec = createDeflateRaw();
  const events = [];
  const OriginalError = globalThis.Error;
  let timer;
  try {
    await new Promise((resolve, reject) => {
      timer = setTimeout(() => reject(new OriginalError('close deadline')), 2000);
      codec.on('error', reject);
      codec.once('close', () => { events.push('close'); resolve(); });
      codec.resume();
      for (let i = 0; i < count; ++i) {
        codec.write('x', error => {
          if (i === 0) globalThis.Error = null;
          events.push(i + (error ? '-' : '+'));
        });
      }
      codec.end(error => events.push(error ? 'end-' : 'end+'));
      codec.destroy();
    });
  } finally {
    globalThis.Error = OriginalError;
    clearTimeout(timer);
  }
  const expected = Array.from({length:count}, (_, i) => i + (i < perTurn ? '+' : '-'));
  expected.push('end-', 'close');
  console.log(events.join(','));
  strictEqual(events.join(','), expected.join(','));
}

// Delivery of the first async completion follows a synchronous flush of
// the remaining writes. These successes retain priority over end errors.
for (const limit of [false, true]) {
  const codec = createDeflateRaw(limit ? {maxOutputLength:0} : {});
  const events = [];
  const count = perTurn + 2;
  let timer;
  try {
    await new Promise((resolve, reject) => {
      timer = setTimeout(() => reject(Error('finalization deadline')), 2000);
      codec.on('error', () => events.push('error'));
      codec.once('close', () => { events.push('close'); resolve(); });
      codec.resume();
      for (let i = 0; i < count; ++i) {
        codec.write('x', error => {
          events.push(i + (error ? '-' : '+'));
          if (!limit && i === perTurn) codec.destroy();
        });
      }
      codec.end(error => events.push(error ? 'end-' : 'end+'));
    });
  } finally { clearTimeout(timer); }
  const expected = Array.from({length:count}, (_, i) => i + '+');
  expected.push('end-');
  if (limit) expected.push('error');
  expected.push('close');
  console.log(events.join(','));
  strictEqual(events.join(','), expected.join(','));
}
