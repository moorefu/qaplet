/* SPDX-License-Identifier: MIT */
import {Writable} from 'node:stream';
import {observe} from 'host:writable';

const backing = Buffer.from('abcdef');
const source = new DataView(backing.buffer, backing.byteOffset, 4);
const drop = new Writable({
  write() {
    observe(8);
    // The hook deliberately drops its callback. The stream still owns the data.
  }
});
if (!drop.write('held')) throw Error('dropped callback write accepted');
drop.destroy();

let complete;
const stream = new Writable({
  highWaterMark: 0,
  write(chunk, encoding, callback) {
    if (!Buffer.isBuffer(chunk) || chunk.buffer !== source.buffer || encoding !== 'buffer') throw Error('backing alias');
    complete = callback;
  },
});
stream.on('close', () => observe(9));
stream.on('drain', () => observe(11));
if (stream.write(source, () => observe(11)) !== false) throw Error('expected backpressure');
globalThis.heldWritable = [stream, drop];
stream.destroy();
await new Promise(resolve => setImmediate(resolve));
if (stream.writableLength !== 4 || !stream.closed) throw Error('expected held write after close');
observe(10);
setTimeout(complete, 1000);
await new Promise(() => {});
