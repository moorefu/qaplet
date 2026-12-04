// SPDX-License-Identifier: MIT
import { Readable, Writable, promises } from 'node:stream';
import { sample, sideBytes } from 'host:backing';

function check(condition, detail) {
  if (!condition) throw new Error(detail);
}
function refused(operation, detail) {
  let error;
  try { operation(); } catch (caught) { error = caught; }
  check(error instanceof RangeError && error.code === 'ERR_QAPLET_LIMIT', detail);
}
const readable = () => new Readable({ highWaterMark: 0, read() {} });
sample(0);

const input = readable();
const spare = readable();
let started, finishWrite;
const ready = new Promise(resolve => { started = resolve; });
const output = new Writable({
  highWaterMark: 0,
  write(chunk, _encoding, done) {
    check(chunk[0] === 23, 'Write sees the mutation through the overlapping read view');
    finishWrite = done;
    started();
  },
});

let backing = new ArrayBuffer(2 * sideBytes);
let readView = Buffer.from(backing, 0, sideBytes);
let writeView = Buffer.from(backing, sideBytes / 2, sideBytes);
let alias = writeView.subarray(0, 1);
readView[sideBytes / 2] = 23;
sample(1);
check(input.push(readView) === false, 'Zero HWM still accepts bytes below the hard limit');
refused(() => input.push(alias), 'Per-side limit applies with aggregate room left');
sample(2);

check(output.write(writeView) === false, 'Zero HWM applies backpressure to the write');
await ready;
refused(() => spare.push(alias), 'Aggregate limit applies across both stream directions');
check(spare.readableLength === 0, 'Refused queue admission leaves the target empty');
backing = readView = writeView = null;
refused(() => Buffer.alloc(1), 'The backing remains charged during concurrent use');
const neighbor = await import('./café space.mjs');
check(neighbor.default === 'café space', 'Real Unicode/space module loads while backing is full');
sample(3);

check(input.read()[sideBytes / 2] === 23, 'Readable returns the original bytes after refusal');
sample(4);
check(spare.push(alias) === false, 'The aggregate queue can reuse released read capacity');
check(spare.read()[0] === 23, 'The re-admitted view shares the same data');
input.destroy();
spare.destroy();

const finished = promises.finished(output, { cleanup: true });
output.end();
finishWrite();
await finished;
sample(5);
refused(() => Buffer.alloc(1), 'The live alias retains capacity after both queues drain');
alias = null;
sample(6);

let replacement = Buffer.alloc(sideBytes, 7);
check(replacement[sideBytes - 1] === 7, 'Freed backing capacity is reusable');
sample(7);
replacement = null;
sample(8);
