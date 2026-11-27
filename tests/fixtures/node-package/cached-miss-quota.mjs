import { Buffer } from 'node:buffer';
import { createRequire } from 'node:module';
import { act } from 'host:package';

const require = createRequire(import.meta.url);
const first = require('one');
let miss;
try { require('./missing.cjs'); } catch (error) { miss = error; }
if (miss?.code !== 'MODULE_NOT_FOUND') throw Error('ordinary miss');

// Preserve room to look up a short request while the resolved filename is longer.
const room = import.meta.dirname.length + 96;
const buffers = [];
while (act('native-room') > room && buffers.length < 4096) buffers.push(Buffer.alloc(1));
if (!buffers.length || act('native-room') > room) throw Error('native pressure did not reach fixture range');

let quota;
try { require('one'); } catch (error) { quota = error; }
if (!(quota instanceof RangeError) || quota.code !== 'ERR_QAPLET_LIMIT') {
  throw Error('cached require must report native quota after an ordinary miss: ' + quota?.code);
}
buffers.length = 0;
if (require('one') !== first) throw Error('cached identity after pressure retires');
act('observe');
