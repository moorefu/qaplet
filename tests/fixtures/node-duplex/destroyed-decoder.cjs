'use strict';
const { writeFileSync } = require('node:fs');
const { Duplex, Transform } = require('node:stream');

const options = { encoding: 'utf8', read() {}, write(chunk, encoding, done) { done(); } };
const pending = Buffer.from([0xe2]);
const retained = [];
for (let i = 0; i < 128; i++) {
  const Stream = i % 2 ? Duplex : Transform;
  const stream = new Stream(options);
  stream.push(pending);
  stream.destroy();
  retained.push(stream);
}

setImmediate(() => {
  const inaccessible = retained.every(stream => stream.closed && stream.readableLength === 0 && stream.read() === null);
  let result = 'admitted';
  try { new Duplex(options).destroy(); }
  catch (error) { result = error.code; }
  writeFileSync('result.json', JSON.stringify([inaccessible, result]) + '\n');
});
