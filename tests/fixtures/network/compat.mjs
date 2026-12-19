// SPDX-License-Identifier: MIT
import {randomBytes} from 'node:crypto';
import {METHODS, STATUS_CODES} from 'node:http';
import a from 'node:assert';
import strict, {strictEqual} from 'node:assert/strict';
import * as z from 'node:zlib';
import {StringDecoder} from 'node:string_decoder';
import {Buffer} from 'node:buffer';
import {parse, stringify} from 'node:querystring';
import {deprecate} from 'node:util';
import {log} from 'node:console';
import {pipeline} from 'node:stream/promises';
import {Readable, Writable} from 'node:stream';

function source(chunks) {
  let i = 0;
  return new Readable({read() { this.push(i < chunks.length ? chunks[i++] : null); }});
}
function rejectsSync(fn) {
  let failed = false;
  try { fn(); } catch { failed = true; }
  if (!failed) throw Error('expected rejection');
}
strictEqual(randomBytes(0).length, 0);
strictEqual(randomBytes(16).length, 16);
strictEqual(METHODS.includes('GET'), true);
a.equal(1, '1');
rejectsSync(() => strict.equal(1, '1'));
rejectsSync(() => a.notStrictEqual(NaN, NaN));
strictEqual(a.strict, strict);
strictEqual(typeof deprecate, 'function');
const params = parse('q=a+b&q=c&__proto__=plain');
strictEqual(Object.getPrototypeOf(params), null);
strictEqual(params.__proto__, 'plain');
strictEqual(stringify(params), 'q=a%20b&q=c&__proto__=plain');
const b = Buffer.alloc(66000, 42).subarray(11, 65000);
for (const [enc,dec] of [['gzip','gunzip'], ['deflate','inflate'], ['deflateRaw','inflateRaw']]) {
  const compressed = z[enc + 'Sync'](b);
  const decode = z[dec + 'Sync'];
  strictEqual(Buffer.compare(b, decode(compressed)), 0);
  rejectsSync(() => decode(compressed, {maxOutputLength:32}));
  rejectsSync(() => decode(compressed.subarray(0, compressed.length - 3)));
  const make = name => z['create' + name[0].toUpperCase() + name.slice(1)]();
  let received = [];
  await pipeline(source([b.subarray(0,129), b.subarray(129)]), make(enc), make(dec),
    new Writable({highWaterMark:1, write(chunk, _, next) { received.push(chunk); setTimeout(next, 1); }}));
  strictEqual(Buffer.compare(Buffer.concat(received), b), 0);
  const broken = make(dec);
  let failed = false;
  try {
    await pipeline(source([compressed.subarray(0, 3)]), broken,
      new Writable({write(chunk, _, next) { next(); }}));
  } catch { failed = true; }
  strictEqual(failed, true);
  strictEqual(broken.destroyed, true);
  log(enc, 'ok');
}

const writer = z.createDeflateRaw();
const chunks = [];
writer.on('data', b => chunks.push(b));
writer.write('first');
await new Promise((resolve, reject) => {
  writer.once('error', reject);
  writer.flush(z.constants.Z_SYNC_FLUSH, e => e ? reject(e) : resolve());
});
strictEqual(chunks.length > 0, true);
await new Promise((resolve, reject) => {
  writer.once('error', reject);
  writer.once('end', resolve);
  writer.end('second');
});
strictEqual(z.inflateRawSync(Buffer.concat(chunks)).toString(), 'firstsecond');
log('sync flush ok');

// The decoder must stop producing when there is no consumer, then resume.
const body = Buffer.alloc(1200000, 65);
const wire = z.deflateRawSync(body);
const slow = z.createInflateRaw();
let bytes = 0;
await pipeline(source([wire]), slow, new Writable({highWaterMark:1,
  write(chunk, _, next) {
    bytes += chunk.length;
    setTimeout(next, 1);
  }
}));
strictEqual(bytes, body.length);
for (const stalled of [false, true]) {
  const ctrl = new AbortController();
  const stream = z.createInflateRaw({signal:ctrl.signal});
  let failure;
  const closed = new Promise(resolve => {
    stream.on('error', err => { failure = err; });
    stream.once('close', resolve);
  });
  if (stalled) {
    stream.write(wire);
    await new Promise(resolve => setTimeout(resolve, 25));
    strictEqual(stream.readableLength > 0, true);
    strictEqual(stream.readableLength <= stream.readableHighWaterMark + 32768, true);
  }
  ctrl.abort();
  await closed;
  strictEqual(failure?.name, 'AbortError');
  strictEqual(stream.destroyed, true);
}
log('pressure and abort ok');

// Drain exactly one readable watermark before allowing the writer to end.
const exact = z.createInflateRaw();
const span = exact.readableHighWaterMark;
const payload = Buffer.alloc(span, 72);
let finished = false, retired = false;
const teardown = new Promise((resolve, reject) => {
  exact.once('error', reject);
  exact.once('finish', () => { finished = true; });
  exact.once('close', resolve);
});
const receipt = new Promise((resolve, reject) => {
  exact.once('error', reject);
  exact.write(z.deflateRawSync(payload), e => {
    retired = true;
    e ? reject(e) : resolve();
  });
});
await new Promise(resolve => setTimeout(resolve, 20));
strictEqual(retired, false);
strictEqual(exact.readableLength, span);
strictEqual(Buffer.compare(exact.read(span), payload), 0);
async function within(barrier) {
  let watchdog;
  try {
    await Promise.race([barrier, new Promise((_, reject) => {
      watchdog = setTimeout(() => reject(Error('codec did not retire')), 3000);
    })]);
  } finally { clearTimeout(watchdog); }
}
await within(receipt);
exact.end();
exact.resume();
await within(teardown);
strictEqual(finished, true);
log('exact drain ok');

const fast = z.createInflateRaw();
let scheduled = false, sawTurn = false, sent = 0;
fast.on('data', data => {
  sent += data.length;
  if (!scheduled) {
    scheduled = true;
    setImmediate(() => { sawTurn = sent < body.length; });
  }
});
await new Promise((resolve, reject) => {
  fast.once('error', reject);
  fast.once('end', resolve);
  fast.end(wire);
});
strictEqual(sent, body.length);
strictEqual(sawTurn, true);
log('owner yielded');


// A stream-wide budget must also apply across distinct small writes.
const many = z.createDeflateRaw();
const output = [];
let count = 0, observed = false, repeated = false;
many.on('data', block => output.push(block));
await within(new Promise((resolve, reject) => {
  many.once('error', reject);
  many.once('close', resolve);
  setImmediate(() => {
    observed = count <= 4;
    setImmediate(() => { repeated = count <= 8; });
  });
  for (let i = 0; i < 80; i++) many.write('x', () => { count++; });
  many.end();
}));
strictEqual(observed, true);
strictEqual(repeated, true);
strictEqual(count, 80);
strictEqual(z.inflateRawSync(Buffer.concat(output)).toString(), 'x'.repeat(80));
log('writes yielded');

const cancelled = z.createDeflateRaw();
const order = [];
cancelled.resume();
let writesDone;
const delivered = new Promise(resolve => { writesDone = resolve; });
await within(Promise.all([delivered, new Promise((resolve, reject) => {
  cancelled.once('close', resolve);
  cancelled.once('error', reject);
  for (let i = 0; i < 16; i++) cancelled.write('x', () => {
    order.push(i);
    if (order.length === 16) writesDone();
  });
  cancelled.destroy();
})]));
strictEqual(order.join(','), Array.from({length:16}, (_, i) => i).join(','));
log('ordered destroy');
const decoder = new StringDecoder('UTF-8');
const firstBytes = Buffer.from([0, 0xef, 0xbb, 0xbf, 0xf0, 0x9f, 0]);
strictEqual(decoder.write(firstBytes.subarray(1, 6)), '\ufeff');
firstBytes.fill(0);
strictEqual(decoder.end(new Uint8Array([0x98, 0x80])), '\u{1f600}');
strictEqual(decoder.end(Buffer.from([0xe2, 0x82])), '\ufffd');
strictEqual(decoder.end(Buffer.from('ok')), 'ok');strictEqual(STATUS_CODES[101], 'Switching Protocols');
strictEqual(STATUS_CODES[400], 'Bad Request');
strictEqual(STATUS_CODES[503], 'Service Unavailable');
strictEqual(STATUS_CODES[599], undefined);
