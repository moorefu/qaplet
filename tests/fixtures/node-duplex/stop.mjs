/* SPDX-License-Identifier: MIT */
import {Duplex} from 'node:stream';
import {observe} from 'host:duplex';

const stream = new Duplex({
  read() {},
  write(chunk, encoding, done) {
    setTimeout(() => {
      stream.push(chunk);
      done();
      observe(99);
    }, 1000);
  },
});
const backing = Buffer.from('ab');
stream.push(backing);
stream.write(backing);
observe(8);
await new Promise(() => {});
