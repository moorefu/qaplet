// SPDX-License-Identifier: MIT
import { Buffer } from 'node:buffer';
import { Writable } from 'node:stream';

declare global {
  interface QapletBuffer {
    extension(): number;
  }
}

const buffer = Buffer.from(new SharedArrayBuffer(16));
const backing: ArrayBufferLike = buffer.buffer;
const bytes: Uint8Array = buffer;
const slice = buffer.slice(0, 5);
const offset: number = slice.fill(1).readUInt8(0);
const alias = buffer.subarray(0, 3);
const text: string = alias.toString('hex');
const output = new Writable({ write(_value, _encoding, callback) { callback(); } });
output.write(buffer);
output.write(slice);
output.write(alias);
const extension: number = buffer.extension();
void [backing, bytes, offset, text, extension];
