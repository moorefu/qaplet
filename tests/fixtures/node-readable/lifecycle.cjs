/* SPDX-License-Identifier: MIT */
const {Readable, Stream} = require('node:stream');
const {Buffer} = require('node:buffer');
const {writeFileSync} = require('node:fs');

const trace = [];
const turn = () => new Promise(resolve => setImmediate(resolve));
const errorShape = error => [error.name, error.code, error.cause];

async function lifecycle() {
  trace.push(['identity', new Readable() instanceof Stream, require('stream').Readable === Readable]);
  const called = Readable({objectMode: true, read() {}});
  class Derived extends Readable {
    _read() { this.push('derived'); this.push(null); }
  }
  const derived = new Derived();
  trace.push(['construction', called instanceof Readable, called instanceof Stream, called.constructor === Readable,
    called.push('called'), called.read(), Object.getPrototypeOf(Readable) === Stream,
    derived instanceof Derived, derived instanceof Readable, derived.constructor === Derived, derived.read().toString()]);
  called.destroy();
  derived.destroy();
  const canonical = require('node:stream');
  const namespace = await import('node:stream');
  const {syncBuiltinESMExports} = require('node:module');
  const replacement = function Replacement() {};
  canonical.Readable = replacement;
  const held = namespace.Readable === Readable;
  syncBuiltinESMExports();
  const synced = namespace.Readable === replacement;
  canonical.Readable = Readable;
  syncBuiltinESMExports();
  trace.push(['named export', namespace.default === canonical, held, synced, namespace.Readable === Readable]);
  trace.push(['defaults', new Readable().readableHighWaterMark, new Readable({objectMode: true}).readableHighWaterMark,
    new Readable({encoding: 'UTF8'}).readableEncoding]);
  const flow = new Readable({highWaterMark: 0, read(n) { trace.push(['read', n]); }});
  trace.push(['initial', flow.readableFlowing, flow.isPaused()]);
  flow.on('pause', () => trace.push('pause'));
  flow.on('resume', () => trace.push('resume'));
  flow.on('end', () => trace.push('end'));
  flow.on('close', () => trace.push('close'));
  flow.pause().on('data', value => {
    trace.push(['data', value.toString()]);
    if (value[0] === 97) flow.pause();
  });
  trace.push(['accepted', flow.push('a'), flow.push('b'), flow.readableLength]);
  flow.resume();
  await turn();
  trace.push(['paused', flow.readableFlowing, flow.isPaused(), flow.readableLength]);
  flow.push(null);
  flow.resume();
  await turn();

  const setup = new Readable({
    objectMode: true,
    construct(done) { trace.push('construct'); setImmediate(() => { trace.push('constructed'); done(); }); },
    read(n) {
      trace.push(['object read', n]);
      setImmediate(() => { this.push(undefined); this.push(42); this.push(null); });
    },
  });
  trace.push(['construct pending', setup.read(), setup.readableObjectMode, setup.readableHighWaterMark]);
  const values = [];
  for await (const value of setup) values.push(value === undefined ? 'undefined' : value);
  trace.push(['objects', values, setup.readableEnded]);

  const single = new Readable({read() { this.push('r'); this.push(null); }});
  const readable = await new Promise(resolve => single.once('readable', () => resolve(single.read().toString())));
  trace.push(['once readable', readable]);

  const destroyed = new Readable({read() {}, destroy(error, done) {
    trace.push(['destroy hook', error?.message]);
    setImmediate(() => done(error));
  }});
  destroyed.on('error', error => trace.push(['destroy error', error.message]));
  destroyed.on('close', () => trace.push(['read after close', destroyed.read()?.toString(), destroyed.closed]));
  destroyed.push(new DataView(Uint8Array.of(97, 98, 99).buffer));
  destroyed.destroy(new Error('first')).destroy(new Error('second'));
  trace.push(['destroy pending', destroyed.destroyed, destroyed.closed, destroyed.readableLength]);
  await turn();
  await turn();

  for (const destroyOnReturn of [true, false]) {
    const stream = new Readable({objectMode: true, read() {}});
    stream.on('error', error => trace.push(['early error', errorShape(error)]));
    stream.on('close', () => trace.push('early close'));
    stream.push('one');
    stream.push('two');
    const iterator = stream.iterator({destroyOnReturn});
    trace.push(['early', destroyOnReturn, iterator.stream === stream, await iterator.next(), await iterator.return(), stream.destroyed]);
    await turn();
    if (!destroyOnReturn) {
      stream.push(null);
      const rest = [];
      for await (const value of stream) rest.push(value);
      trace.push(['preserved', rest]);
    }
  }

  const control = new AbortController();
  const interrupted = new Readable({read() {}, emitClose: false, signal: control.signal});
  interrupted.on('close', () => trace.push('unexpected close'));
  const iterator = interrupted[Symbol.asyncIterator]();
  setImmediate(() => control.abort('reason'));
  try { await iterator.next(); }
  catch (error) { trace.push(['abort', errorShape(error), interrupted.destroyed, interrupted.closed]); }

  for (const emitClose of [true, false]) {
    const closed = new Readable({emitClose, read() {}});
    const waiting = closed[Symbol.asyncIterator]();
    let outcome = 'pending';
    waiting.next().then(() => { outcome = 'resolved'; }, error => { outcome = error.code; });
    setImmediate(() => closed.destroy());
    await turn();
    await turn();
    trace.push(['premature close', emitClose, outcome]);
  }

  const bad = new Readable({read() {}, autoDestroy: false});
  bad.on('error', error => trace.push(['invalid', errorShape(error)]));
  trace.push(['bad push', bad.push(83), bad.destroyed]);
  await turn();
}

async function decode() {
  for (const [encoding, chunks] of [
    ['utf8', [[0xef, 0xbb], [0xbf, 0xe0], [0x80], [0x80, 0xf0, 0x9f], [0x98, 0x80, 0xc2]]],
    ['utf16le', [[0x3d, 0xd8], [0x00], [0xde, 0x41], [0x00, 0x61]]],
    ['base64', [[1], [2, 3, 4], [5]]],
    ['base64url', [[0xff], [0xfe]]],
    ['hex', [[0xff], [0x01]]],
    ['ascii', [[0xff], [0x61]]],
  ]) {
    const stream = new Readable({encoding, read() {}, highWaterMark: 4});
    const reads = [];
    for (const chunk of chunks) {
      const pushed = stream.push(Buffer.from(chunk));
      reads.push([pushed, stream.readableLength, stream.read()]);
    }
    stream.push(null);
    reads.push([stream.readableLength, stream.read()]);
    trace.push([encoding, reads]);
  }
  const buffered = new Readable({read() {}});
  buffered.push(Buffer.from([0xf0, 0x9f]));
  buffered.push(Buffer.from([0x8c, 0xa6, 0x41]));
  buffered.setEncoding('utf-8');
  trace.push(['convert queue', buffered.readableEncoding, buffered.readableLength, buffered.read(2), buffered.read()]);

  let callbacks = 0;
  const byteChunks = new Readable({read() { callbacks++; this.push(Buffer.alloc(65_537, 1)); this.push(null); }});
  const bytes = byteChunks.read();
  trace.push(['large single push', bytes.length, bytes[65_536], callbacks]);
}

lifecycle().then(decode).then(() => {
  writeFileSync(process.argv[2], JSON.stringify(trace));
});
