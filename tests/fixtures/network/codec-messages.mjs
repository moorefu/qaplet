// SPDX-License-Identifier: MIT
// Differential checks for both the locked Node oracle and the Network CLI.
import z, {constants} from 'node:zlib';
import {strictEqual} from 'node:assert/strict';
import {Buffer} from 'node:buffer';

function rejects(run, name, code) {
  let error;
  try { run(); } catch (cause) { error = cause; }
  strictEqual(error?.name, name);
  strictEqual(error?.code, code);
}
strictEqual(z.Z_DEFAULT_WINDOWBITS, 15);
strictEqual(z.Z_SYNC_FLUSH, 2);
strictEqual(z.Z_FULL_FLUSH, 3);
strictEqual(z.Z_SYNC_FLUSH, constants.Z_SYNC_FLUSH);
for (const make of [z.createDeflateRaw, z.createInflateRaw]) {
  for (const windowBits of [0, 7, 16, Infinity])
    rejects(() => make({windowBits}), 'RangeError', 'ERR_OUT_OF_RANGE');
  for (const windowBits of ['12', true, null])
    rejects(() => make({windowBits}), 'TypeError', 'ERR_INVALID_ARG_TYPE');
  const stream = make();
  rejects(() => stream.flush(-1), 'RangeError', 'ERR_OUT_OF_RANGE');
  rejects(() => stream.flush('2'), 'TypeError', 'ERR_INVALID_ARG_TYPE');
  stream.close();
}
rejects(() => z.gzipSync('x', {windowBits:8}), 'RangeError', 'ERR_OUT_OF_RANGE');
for (const bits of [8, 9, 10, 12.5, 15, undefined, NaN]) {
  const data = z.deflateSync('wire', {windowBits:bits});
  // The wrapper must reflect the requested window, not a hardcoded 15.
  strictEqual(8 + (data[0] >> 4), Math.max(9, Math.trunc(bits || 15)));
  strictEqual(z.inflateSync(data, {windowBits:0}).toString(), 'wire');
  const raw = z.deflateRawSync('wire', {windowBits:bits});
  strictEqual(z.inflateRawSync(raw, {windowBits:bits}).toString(), 'wire');
}
strictEqual(z.gunzipSync(z.gzipSync('wire'), {windowBits:0}).toString(), 'wire');
console.log('codec windows ok');

function flush(stream, kind) {
  return new Promise((resolve, reject) => {
    stream.once('error', reject);
    function done(error) {
      stream.removeListener('error', reject);
      error ? reject(error) : resolve();
    }
    if (kind === undefined) stream.flush(done);
    else stream.flush(kind, done);
  });
}
function collect(stream) {
  const blocks = [];
  stream.on('data', chunk => blocks.push(chunk));
  return () => Buffer.concat(blocks.splice(0));
}
async function close(stream) {
  const done = new Promise(resolve => stream.once('close', resolve));
  stream.close();
  stream.close();
  await done;
  strictEqual(stream.destroyed, true);
}

const marker = Buffer.from([0, 0, 255, 255]);
const payload = Buffer.alloc(512);
for (let i = 0, seed = 7; i < payload.length; ++i) {
  seed = (1664525 * seed + 1013904223) >>> 0;
  payload[i] = seed >>> 24;
}
const repeated = Buffer.concat([payload, payload, payload]);
strictEqual(z.deflateRawSync(repeated, {windowBits:9}).length >
            z.deflateRawSync(repeated, {windowBits:12}).length, true);
for (const reset of [false, true]) {
  const encoder = z.createDeflateRaw({windowBits:12});
  const decoder = z.createInflateRaw({windowBits:12});
  const encoded = collect(encoder), decoded = collect(decoder);
  const messages = [];
  for (let n = 0; n < 3; ++n) {
    encoder.write(payload.subarray(0, 11));
    encoder.write(payload.subarray(11));
    await flush(encoder, z.Z_SYNC_FLUSH);
    const wire = encoded();
    strictEqual(wire.subarray(-4).equals(marker), true);
    messages.push(wire);
    // Remove then restore the four-byte trailer across input boundaries.
    decoder.write(wire.subarray(0, 1));
    decoder.write(wire.subarray(1, -4));
    decoder.write(marker.subarray(0, 2));
    decoder.write(marker.subarray(2));
    await flush(decoder);
    strictEqual(decoded().equals(payload), true);
    if (reset) { encoder.reset(); decoder.reset(); }
  }
  for (const wire of messages.slice(1)) {
    if (reset) strictEqual(wire.equals(messages[0]), true);
    else strictEqual(wire.length < messages[0].length, true);
  }
  await Promise.all([close(encoder), close(decoder)]);
  console.log(reset ? 'codec reset ok' : 'codec takeover ok');
}

// Queue both calls before either callback. A later message must not be
// visible in its predecessor's flush callback. Full flush drops history.
const stream = z.createDeflateRaw({windowBits:12});
const take = collect(stream);
const messages = [];
await new Promise((resolve, reject) => {
  stream.once('error', reject);
  for (let n = 0; n < 2; n++) {
    stream.write(payload);
    stream.flush(error => {
      if (error) return reject(error);
      messages.push(take());
      if (n === 1) resolve();
    });
  }
});
strictEqual(messages.length, 2);
strictEqual(messages[0].subarray(-4).equals(marker), true);
strictEqual(messages[0].equals(messages[1]), true);
await close(stream);
console.log('codec queued flush ok');
