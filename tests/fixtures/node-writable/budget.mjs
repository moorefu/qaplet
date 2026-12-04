/* SPDX-License-Identifier: MIT */
import {Stream, Writable} from 'node:stream';
import {observe} from 'host:writable';

const check = (condition, property) => { if (!condition) throw Error(property); };
const limited = operation => {
  let error;
  try { operation(); } catch (caught) { error = caught; }
  check(error instanceof RangeError && error.code === 'ERR_QAPLET_LIMIT', 'synchronous admission error');
};
const turn = () => new Promise(resolve => setImmediate(resolve));

let settleA, settleB, closeA;
let callsA = 0, callsB = 0, canceledDrains = 0, observedClose = 0;
const a = new Writable({
  highWaterMark: 0,
  write(chunk, encoding, done) { callsA++; settleA = done; },
  destroy(error, done) { closeA = done; },
});
a.on('drain', () => canceledDrains++);
a.on('close', () => observedClose++);
const b = new Writable({
  highWaterMark: 0,
  write(chunk, encoding, done) { callsB++; settleB = done; },
});
limited(() => new Writable());
limited(() => new Stream());
observe(-1);
let refusedCallbacks = 0;
const onRefused = () => refusedCallbacks++;
limited(() => a.end('abcd12345678', 'hex', onRefused));
limited(() => a.end('abcdef', onRefused));
check(a.writable && !a.writableEnded && a.writableLength === 0 && callsA === 0, 'end refusal before mutation');
observe(0);

check(a.write('abcd') === false, 'first byte write accepted');
limited(() => a.write('zz', onRefused));
check(b.write('1234') === false, 'second byte write accepted');
limited(() => b.write('q', onRefused));
check(b.write(new Uint8Array(0)) === false, 'zero byte write is an accepted item');
limited(() => a.write('', onRefused));
check(a.writableLength === 4 && b.writableLength === 4 && callsA === 1 && callsB === 1,
  'no rejected hook or public length mutation');
observe(1);

a.destroy();
await turn();
check(a.destroyed && !a.closed && a.writableLength === 4, 'pending destroy hook');
limited(() => new Writable());
observe(2);
closeA();
await turn();
check(a.closed && observedClose === 1 && a.writableLength === 4, 'close delivered ahead of write retirement');
limited(() => new Writable());
observe(3);

settleA();
check(a.writableLength === 0 && canceledDrains === 0, 'late settlement releases without drain');
observe(4);
const objects = [];
let settleObject, objectCalls = 0;
const c = new Writable({
  objectMode: true,
  highWaterMark: 0,
  write(chunk, encoding, done) {
    check(chunk === objects[objectCalls++] && encoding === null, 'object identity');
    settleObject = done;
  }
});
settleB();
check(callsB === 2, 'zero byte write is delivered');
settleB();
b.end();

objects.push({}, 7);
check(c.write(objects[0], () => {}) === false && c.write(objects[1], () => {}) === false, 'object items accepted');
limited(() => c.write('one too many', onRefused));
check(c.writableLength === 2 && objectCalls === 1, 'side item refusal preserves queue');
observe(5);
settleObject();
settleObject();
c.end();
await turn();

let settleText;
const text = new Writable({decodeStrings: false, write(chunk, encoding, done) { settleText = done; }});
limited(() => text.write('é🙂', onRefused));
check(text.writableLength === 0 && !settleText, 'UTF-8 queue bytes independent of string length');
check(text.write('éa') && text.writableLength === 2, 'raw text uses Node length units');
observe(6);
settleText();
text.end();
await turn();
check(refusedCallbacks === 0, 'refusals never acknowledge acceptance');
observe(7);

for (const queued of [false, true]) {
  const original = Error('write callback threw');
  let complete, queuedCallbacks = 0;
  const stream = new Writable({
    write(chunk, encoding, done) { complete = done; },
  });
  stream.write('abc', error => {
    check(error == null, 'closed active write completes successfully');
    throw original;
  });
  if (queued) stream.write('de', () => queuedCallbacks++);
  stream.destroy();
  await turn();
  check(stream.closed && stream.writableLength === (queued ? 5 : 3), 'closed with unsettled writes');
  if (queued) observe(9);
  let thrown;
  try { complete(); } catch (error) { thrown = error; }
  check(thrown === original && stream.writableLength === (queued ? 2 : 0) && !queuedCallbacks,
    'callback throw preserves remaining queued writes');
  globalThis[queued ? 'closedWithQueuedWrite' : 'closedWithoutQueuedWrite'] = stream;
  observe(queued ? 10 : 8);
}
