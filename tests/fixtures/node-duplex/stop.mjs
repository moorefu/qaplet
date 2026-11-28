/* SPDX-License-Identifier: MIT */
import {Duplex} from 'node:stream';
import {observe} from 'host:duplex';

observe(-1);
const backing = Buffer.from('ab');
observe(-2);
let settle;
const stream = new Duplex({
  read() {},
  write(chunk, encoding, done) { settle = done; },
});
stream.push(backing);
stream.write(backing);
globalThis.heldDuplex = stream;
await new Promise(resolve => setImmediate(resolve));
observe(14);
setTimeout(() => {
  stream.push(backing);
  settle();
  observe(99);
}, 1000);
await new Promise(() => {});
