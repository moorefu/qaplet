const {Readable} = require('node:stream');
const {Buffer} = require('node:buffer');
const {writeFileSync} = require('node:fs');

const state = [];
const stream = new Readable({highWaterMark: 3, read() {}});
stream.setEncoding('utf8');
state.push(['hwm', stream.readableHighWaterMark]);
state.push(['split', stream.push(Buffer.from([0xf0, 0x9f])), stream.readableLength, stream.read()]);
state.push(['complete', stream.push(Buffer.from([0x98, 0x80, 0x78])), stream.readableLength]);
state.push(['consume', stream.read(2), stream.readableLength, stream.read()]);
state.push(['eof', stream.push(null), stream.read(), stream.readableEnded]);
stream.once('end', () => state.push(['end', stream.readableEnded]));
stream.once('close', () => state.push(['close', stream.closed]));

const object = new Readable({objectMode: true, highWaterMark: 1, read() {}});
const identity = {tag: 'identity'};
state.push(['object', object.push(identity), object.readableLength, object.read() === identity]);
object.push('tail');
object.push(null);

(async () => {
  const seen = [];
  for await (const value of object) seen.push(value);
  state.push(['iterator', seen, object.readableEnded]);
  setImmediate(() => writeFileSync(process.argv[2], JSON.stringify(state)));
})();
