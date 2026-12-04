import { Buffer } from 'node:buffer';
import { createRequire } from 'node:module';
import { act } from 'host:package';

const require = createRequire(import.meta.url);
const first = require('one');
const short = require('two');
if (first?.value !== 42 || short !== 42 ||
    Buffer.byteLength(require.resolve('one')) <= Buffer.byteLength(require.resolve('two'))) {
  throw Error('expected warmed packages with different resolved path lengths');
}

let miss;
try { require('./missing.cjs'); } catch (error) { miss = error; }
if (miss?.code !== 'MODULE_NOT_FOUND') throw Error('ordinary miss');

// Live one-byte buffers step through the native budget while retaining both cache entries.
const buffers = [];
let roomAtRefusal;
while (buffers.length < 4096) {
  buffers.push(Buffer.alloc(1));
  const room = act('native-room');
  try {
    if (require('one') !== first) throw Error('cached identity before native quota');
  } catch (error) {
    if (!(error instanceof RangeError) || error.code !== 'ERR_QAPLET_LIMIT') throw error;
    roomAtRefusal = room;
    break;
  }
}
if (roomAtRefusal === undefined) throw Error('cached require did not report native quota');
if (require('two') !== short || act('native-room') > roomAtRefusal) {
  throw Error('short cached require must still fit at the long path refusal');
}

buffers.length = 0;
if (require('one') !== first) throw Error('cached identity after pressure retires');
act('observe');
