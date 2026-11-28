/* SPDX-License-Identifier: MIT */
import stream, {Readable, Writable} from 'node:stream';
import {createRequire} from 'node:module';
import {observe} from 'host:readable';

const check = (value, detail) => { if (!value) throw Error(detail); };
const limited = operation => {
  let caught;
  try { operation(); } catch (error) { caught = error; }
  check(caught instanceof RangeError && caught.code === 'ERR_QAPLET_LIMIT', 'synchronous preflight');
};
const turn = () => new Promise(resolve => setImmediate(resolve));
const require = createRequire(import.meta.url);

check(stream === require('stream') && stream.Readable === Readable, 'shared module identity');
const text = new Readable({encoding: 'utf8', highWaterMark: 3, read() {}});
const raw = new Readable({highWaterMark: 0, read() {}});
limited(() => new Writable());
limited(() => text.push('é🙂'));
check(!text.readableLength, 'refusal has no data');
const source = Buffer.from('abcd');
const alias = new DataView(source.buffer, source.byteOffset, source.byteLength);
check(raw.push(alias) === false, 'zero HWM accepts before returning false');
text.push(Buffer.from([0xf0, 0x9f]));
limited(() => text.push(Buffer.from([0x98, 0x80, 0x78])));
check(!text.readableLength && raw.readableLength === 4, 'refusal keeps decoder state');
observe(0);

const prefix = raw.read(1);
check(prefix.toString() === 'a' && prefix.buffer === source.buffer, 'partial read keeps backing alias');
check(text.push(Buffer.from([0x98, 0x80, 0x78])) === false && text.readableLength === 3,
  'text watermark measures UTF-16 units');
observe(1);
raw.destroy();
await turn();
check(raw.closed && raw.readableLength === 3, 'close preserves explicitly readable data');
limited(() => new Readable());
observe(2);

check(raw.read().toString() === 'bcd' && text.read(2) === '😀', 'consumption releases queue ownership');
check(prefix.toString() === 'a' && prefix.buffer === source.buffer, 'consumed backing remains held by the caller');
observe(3);

const objects = new Readable({objectMode: true, highWaterMark: 1, read() {}});
const value = {held: true};
check(objects.push(value) === false && objects.push(undefined) === false, 'object mode ignores byte size');
limited(() => objects.push(3));
limited(() => text.push('x'));
observe(4);
check(objects.read() === value && objects.read() === undefined && objects.read() === null, 'object identity and temporary empty');
check(text.read() === 'x', 'decoder suffix');
text.destroy();
objects.destroy();
await turn();

const converted = new Readable({read() {}});
converted.push('abcde');
limited(() => converted.setEncoding('base64'));
check(converted.readableEncoding === null && converted.readableLength === 5, 'conversion rejected without changing queue');
check(converted.read().toString() === 'abcde', 'original bytes survive rejection');
converted.destroy();
await turn();
observe(5);
check(prefix.toString() === 'a', 'retained caller alias is live after queue retirement');
