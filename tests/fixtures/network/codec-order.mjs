// SPDX-License-Identifier: MIT
// Qaplet-specific delivery barrier. Node's asynchronous zlib can close
// before callbacks. The portable differential checks ordering separately.
import {createDeflateRaw, createInflateRaw} from 'node:zlib';
import {Buffer} from 'node:buffer';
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

// A sync-flushed raw block containing "ok". Reset must discard the
// dictionary without granting the stream another output allowance.
const wire = Buffer.from('cacf06000000ffff', 'hex');
for (const maxOutputLength of [3, 4]) {
  const stream = createInflateRaw({maxOutputLength});
  let text = '', failure;
  stream.on('data', chunk => { text += chunk.toString(); });
  const closed = new Promise(resolve => stream.once('close', resolve));
  stream.on('error', error => { failure = error; });
  for (let i = 0; i < 2; ++i) {
    stream.write(wire);
    const error = await new Promise(resolve => stream.flush(resolve));
    if (!error) stream.reset();
    else {
      strictEqual(i, 1);
      strictEqual(maxOutputLength, 3);
      strictEqual(/output limit/.test(error.message), true);
    }
  }
  if (maxOutputLength === 4) stream.close();
  await closed;
  strictEqual(text, maxOutputLength === 4 ? 'okok' : 'ok');
  strictEqual(Boolean(failure), maxOutputLength === 3);
}

// With no reader, a parked write owns its offset until close/abort.
// The queued flush and reset still have to retire in order.
for (const abort of [false, true]) {
  const controller = new AbortController();
  const stream = createInflateRaw({signal:controller.signal, highWaterMark:1});
  const events = [];
  const closed = new Promise(resolve => stream.once('close', () => { events.push('close'); resolve(); }));
  stream.on('error', error => events.push(error.name));
  const record = name => error => events.push(name + (error ? '-' : '+'));
  strictEqual(stream.write(wire, record('write')), false);
  stream.flush(record('flush'));
  stream.reset();
  strictEqual(stream.readableLength, 2);
  if (abort) controller.abort();
  else stream.close();
  await closed;
  strictEqual(events.join(','), abort ? 'write-,flush-,AbortError,close' : 'write-,flush-,close');
  strictEqual(stream.writableLength, 0);
}
console.log('codec budgets and teardown ok');
