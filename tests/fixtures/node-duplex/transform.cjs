'use strict';
const { writeFileSync } = require('node:fs');
const { Duplex, PassThrough, Readable, Transform, Writable } = require('node:stream');
const trace = [];
const transform = new Transform({
  writableObjectMode: true,
  writableHighWaterMark: 1,
  readableHighWaterMark: 2,
  construct(done) {
    trace.push(['construct', this === transform]);
    process.nextTick(done);
  },
  transform(item, encoding, done) {
    trace.push(['transform', item.id, this === transform]);
    done(null, item.id);
  },
  flush(done) {
    trace.push(['flush']);
    done(null, '!');
  }
});
trace.push(['identity', transform instanceof Transform, transform instanceof Duplex,
  transform instanceof Writable, transform instanceof Readable]);
trace.push(['options', transform.writableObjectMode, transform.readableObjectMode,
  transform.writableHighWaterMark, transform.readableHighWaterMark]);
trace.push(['write', transform.write({ id: 'ab' }, error => trace.push(['callback', error?.code ?? null]))]);
transform.on('drain', () => {
  trace.push(['drain']);
  transform.end({ id: 'cd' }, error => trace.push(['end callback', error?.code ?? null]));
});
transform.on('finish', () => trace.push(['finish']));
transform.on('end', () => trace.push(['end']));
transform.on('close', () => {
  trace.push(['close']);
  const pass = new PassThrough({ objectMode: true });
  const value = { marker: true };
  trace.push(['pass identity', pass instanceof PassThrough, pass instanceof Transform]);
  pass.on('data', item => trace.push(['same chunk', item === value]));
  pass.on('close', () => writeFileSync('result.json', JSON.stringify(trace) + '\n'));
  pass.end(value);
});
setImmediate(() => {
  trace.push(['buffered', transform.readableLength, transform.writableLength]);
  transform.on('data', chunk => trace.push(['data', chunk.toString()]));
});
