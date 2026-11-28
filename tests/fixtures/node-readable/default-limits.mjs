/* SPDX-License-Identifier: MIT */
import {Readable, Writable} from 'node:stream';
import {writeFileSync} from 'node:fs';

const check = (value, detail) => { if (!value) throw Error(detail); };
const limited = operation => {
  let caught;
  try { operation(); } catch (error) { caught = error; }
  check(caught instanceof RangeError && caught.code === 'ERR_QAPLET_LIMIT', 'synchronous preflight');
};
const turn = () => new Promise(resolve => setImmediate(resolve));
const bytes = () => new Readable({highWaterMark: 0, read() {}});
const objects = () => new Readable({objectMode: true, read() {}});

const streams = Array.from({length: 128}, bytes);
limited(() => new Writable());
streams[0].destroy();
await turn();
const replacement = new Writable();
replacement.destroy();
for (const stream of streams) stream.destroy();
await turn();

const slabs = Array.from({length: 9}, bytes);
const slab = Buffer.alloc(1024 * 1024);
for (const stream of slabs.slice(0, 8)) check(stream.push(slab) === false, 'HWM independent of hard cap');
limited(() => slabs[0].push('x'));
limited(() => slabs[8].push('x'));
check(slabs[8].readableLength === 0 && slabs[0].read() === slab, 'byte refusal has no effect on the original queue');
check(slabs[8].push('x') === false && slabs[8].read().toString() === 'x', 'released instance byte capacity is reusable');
for (const stream of slabs) stream.read();
for (const stream of slabs) stream.destroy();
await turn();

const decoded = new Readable({encoding: 'utf16le', highWaterMark: 0, read() {}});
check(decoded.push(slab) === false && decoded.readableLength === 524288, 'first decoded slab is accepted');
check(decoded.push(slab) === false && decoded.readableLength === 1048576, 'decoded slabs fill the side exactly');
limited(() => decoded.push(Buffer.from([0, 0])));
check(decoded.readableLength === 1048576 && decoded.read(1) === '\0', 'decoded refusal preserves the queue');
check(decoded.push(Buffer.from([0, 0])) === false, 'a partial read restores decoded capacity');
check(decoded.read() === '\0'.repeat(1048576), 'both pushes retain all decoded text');
decoded.destroy();
await turn();

const queues = Array.from({length: 17}, objects);
for (const stream of queues.slice(0, 16)) {
  for (let index = 0; index < 256; index++) stream.push(index);
}
limited(() => queues[0].push(256));
limited(() => queues[16].push(0));
check(queues[0].read() === 0 && queues[16].push(0) && queues[16].read() === 0, 'released instance item capacity is reusable');
for (let index = 1; index < 256; index++) check(queues[0].read() === index, 'no loss after refusal');
for (const stream of queues) stream.destroy();
await turn();

writeFileSync(process.argv[2], '23 default Readable budgets pass\n');
