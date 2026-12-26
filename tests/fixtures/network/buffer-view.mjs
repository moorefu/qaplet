// SPDX-License-Identifier: MIT
import {Buffer} from 'node:buffer';

function check(ok, label) {
  if (!ok) throw Error(label);
}
function outOfRange(fn) {
  try { fn(); } catch (error) {
    if (error instanceof RangeError) return;
    throw error;
  }
  throw Error('expected RangeError');
}

const View = Buffer[Symbol.species];
const bytes = new Uint8Array(12).fill(0xaa);
const whole = new View(bytes.buffer);
const span = new DataView(bytes.buffer, 2, 8);
const part = new View(span.buffer, span.byteOffset, span.byteLength);
check(Buffer.isBuffer(whole) && Buffer.isBuffer(part) && part instanceof View, 'brand');
check(part.buffer === bytes.buffer && part.byteOffset === 2 && part.length === 8, 'range');
check(part.writeUInt16BE(0xfeff, 0) === 2 && part.readUInt16BE() === 0xfeff, 'uint16');
check(part.writeUIntBE(0x8123fedcba98, 2, 6) === 8, 'uint48');
check(whole.toString('hex') === 'aaaafeff8123fedcba98aaaa', 'shared writes');
check(part.readUInt32BE(4) === 0xfedcba98, 'unsigned uint32');
bytes[2] = 0x80;
check(part.readUInt32BE() === 0x80ff8123, 'shared reads');
const tail = new View(part.buffer, part.byteOffset + 2, part.length - 2);
check(tail.readUInt16BE() === 0x8123 && tail.byteLength === 6, 'split');
check(new View(bytes.buffer, 12, 0).length === 0, 'empty end');
const before = whole.toString('hex');
outOfRange(() => new View(bytes.buffer, -1, 1));
outOfRange(() => new View(bytes.buffer, 11, 2));
outOfRange(() => part.readUInt32BE(5));
outOfRange(() => part.writeUInt16BE(1, 7));
outOfRange(() => part.writeUIntBE(1, 3, 6));
outOfRange(() => part.writeUIntBE(2 ** 48, 2, 6));
outOfRange(() => part.writeUIntBE(1, 0, 7));
check(whole.toString('hex') === before, 'failed writes must leave storage intact');
const copy = part.map(byte => byte);
check(Buffer.isBuffer(copy) && copy.equals(part) && copy.buffer !== part.buffer, 'map allocation');
console.log('buffer-view', before);
