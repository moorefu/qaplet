// SPDX-License-Identifier: MIT
// Qaplet-specific delivery barrier. Node's asynchronous zlib can close
// before callbacks. The portable differential checks ordering separately.
import {createDeflateRaw} from 'node:zlib';
import {strictEqual} from 'node:assert/strict';

for (const count of [4, 16]) {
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
  const expected = Array.from({length:count}, (_, i) => i + (i < 4 ? '+' : '-'));
  expected.push('end-', 'close');
  console.log(events.join(','));
  strictEqual(events.join(','), expected.join(','));
}
