'use strict';
const { writeFileSync } = require('node:fs');
const { Duplex, Readable, Stream, Writable } = require('node:stream');
const trace = [];
const stream = new Duplex({
  allowHalfOpen: false,
  read() {
    this.push('input');
    this.push(null);
  },
  write(chunk, encoding, done) {
    trace.push(['write', chunk.toString(), encoding]);
    done();
  },
});
trace.push(['identity', stream instanceof Duplex, stream instanceof Readable,
  stream instanceof Writable, stream instanceof Stream]);
stream.on('data', chunk => trace.push(['data', chunk.toString()]));
stream.on('end', () => {
  trace.push(['end', stream.writableEnded]);
  stream.write('reply', error => trace.push(['write callback', error?.code ?? null]));
});
stream.on('finish', () => trace.push(['finish', stream.writableFinished]));
stream.on('close', () => {
  trace.push(['close', stream.readableEnded, stream.writableFinished]);
  writeFileSync('result.json', JSON.stringify(trace) + '\n');
});
