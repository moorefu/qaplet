/* SPDX-License-Identifier: MIT */
import {Readable} from 'node:stream';
import {observe} from 'host:readable';

const bytes = Buffer.from([0xf0, 0x9f, 0x98, 0x80]);
const stream = new Readable({encoding: 'utf8', read() {}});
stream.push(bytes.subarray(0, 2));
const iterator = stream[Symbol.asyncIterator]();
const result = iterator.next();
result.then(() => observe(99), () => observe(99));
globalThis.held = {stream, iterator, bytes};
await new Promise(resolve => setImmediate(resolve));
observe(6);
setTimeout(() => { stream.push(bytes.subarray(2)); observe(99); }, 1000);
await result;
