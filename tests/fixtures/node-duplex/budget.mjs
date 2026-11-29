/* SPDX-License-Identifier: MIT */
import {Duplex, PassThrough, Writable} from 'node:stream';
import {observe} from 'host:duplex';

const check = (condition, detail) => { if (!condition) throw Error(detail); };
const limited = operation => {
  let error;
  try { operation(); } catch (cause) { error = cause; }
  check(error instanceof RangeError && error.code === 'ERR_QAPLET_LIMIT', 'synchronous limit rejection');
};
const turn = () => new Promise(resolve => setImmediate(resolve));

observe(-1);
const backing = Buffer.from('abcd');
observe(-2);
let settle;
const duplex = new Duplex({
  read() {},
  write(chunk, encoding, done) { settle = done; },
});
duplex.push(backing);
duplex.write(backing.subarray(0, 3));
limited(() => duplex.push('x'));
limited(() => duplex.write('x'));
check(duplex.readableLength === 4 && duplex.writableLength === 3, 'rejection leaves both sides unchanged');
observe(0);
duplex.destroy();
await turn();
check(duplex.closed, 'close can precede write settlement');
check(duplex.push(backing) === false, 'late read result suppressed');
observe(1);
settle();
observe(2);
check(duplex.read().buffer === backing.buffer, 'close preserves existing explicit read and backing identity');
observe(3);

const objects = new Duplex({
  objectMode: true, read() {},
  write(item, encoding, done) { settle = done; },
});
objects.push({id: 1});
objects.push({id: 2});
limited(() => objects.push({id: 3}));
objects.write({id: 4});
limited(() => objects.write({id: 5}));
observe(4);
check(objects.read().id === 1 && objects.read().id === 2, 'object queue order');
settle();
objects.destroy();
await turn();
observe(5);

const source = new PassThrough();
const sink = new Writable({emitClose: false, write(chunk, encoding, done) { done(); }});
const extra = () => {};
sink.on('finish', extra);
sink.on('close', extra);
limited(() => source.pipe(sink));
check(source.listenerCount('end') === 0 && source.listenerCount('data') === 0 &&
  sink.listenerCount('error') === 0 && sink.listenerCount('finish') === 1, 'failed pipe admission rolls back');
sink.removeListener('finish', extra);
sink.removeListener('close', extra);
source.pipe(sink);
limited(() => new Duplex());
observe(6);
sink.destroy();
await turn();
check(source.listenerCount('data') === 0 && sink.listenerCount('error') === 0, 'hidden close detaches pipe');
source.destroy();
await turn();
observe(7);
check(backing.toString() === 'abcd', 'caller alias survives queue ownership');

let finishDestroy;
const decoding = new Duplex({
  encoding: 'utf8',
  read() {},
  write(chunk, encoding, done) { settle = done; },
  destroy(error, done) { finishDestroy = done; },
});
decoding.push(Buffer.from([0x61, 0xe2]));
decoding.write(backing.subarray(0, 3));
observe(8);
decoding.destroy();
observe(9);
finishDestroy();
await turn();
check(decoding.closed && decoding.push(null) === false && decoding.readableLength === 1,
  'late EOF does not publish a decoder tail on a destroyed Duplex');
observe(10);
check(decoding.read() === 'a' && decoding.read() === null, 'decoded text remains available to read');
observe(11);
settle();
observe(12);

const recoded = new Duplex({read() {}});
recoded.push(Buffer.from([0xe2]));
recoded.destroy();
await turn();
recoded.setEncoding('utf8');
check(recoded.closed && recoded.readableLength === 0 && recoded.read() === null,
  'encoding a closed Duplex does not retain an unreadable tail');
observe(13);
