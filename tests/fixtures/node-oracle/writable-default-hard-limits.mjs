/* SPDX-License-Identifier: MIT */
import {Stream, Writable} from 'node:stream';
import {writeFileSync} from 'node:fs';
const check = (value, message) => { if (!value) throw Error(message); };
const limited = action => {
  let error;
  try { action(); } catch (caught) { error = caught; }
  check(error instanceof RangeError && error.code === 'ERR_QAPLET_LIMIT', 'expected a synchronous queue quota error');
};
const tick = () => new Promise(resolve => setImmediate(resolve));
const streams = Array.from({length:128}, (_, i) => i % 2 ? new Stream() : new Writable());
limited(() => new Writable());
limited(() => new Stream());
for (const stream of streams) if (stream instanceof Writable) stream.destroy();
await tick();
const bytes = Buffer.alloc(1024 * 1024);
const byteStream = () => {
  let complete;
  const stream = new Writable({highWaterMark:0, write(chunk, encoding, callback) { complete = callback; }});
  return {stream, retire() { stream.destroy(); complete(); }};
};
const byteStreams = Array.from({length:8},byteStream);
for (const {stream} of byteStreams) check(stream.write(bytes) === false, 'one-mebibyte accepted byte write');
limited(() => byteStreams[0].stream.write('x'));
const spare = byteStream();
limited(() => spare.stream.write('x'));
byteStreams.shift().retire();
check(spare.stream.write('x') === false, 'instance byte quota restored on physical settlement');
for (const entry of [...byteStreams,spare]) entry.retire();
await tick();

const objectStream = () => {
  let complete;
  const stream = new Writable({objectMode:true, highWaterMark:0, write(value, encoding, callback) { complete = callback; }});
  return {stream, retire() { stream.destroy(); complete(); }};
};
const objectStreams = Array.from({length:16},objectStream);
for (const {stream} of objectStreams) for (let i=0;i<256;i++) check(stream.write(i) === false, 'one accepted object item');
limited(() => objectStreams[0].stream.write(256));
const extra = objectStream();
limited(() => extra.stream.write(0));
objectStreams.shift().retire();
check(extra.stream.write(0) === false, 'instance object quota restored after cancellation retirement');
for (const entry of [...objectStreams,extra]) entry.retire();
await tick();
writeFileSync(process.argv[2],'22 default Writable budgets pass\n');
