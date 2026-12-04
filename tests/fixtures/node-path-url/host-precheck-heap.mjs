import path from 'node:path';
import {observe, pathBytes} from 'host:path08';

const units = 3 * 1024 * 1024;
const large = 'é'.repeat(units);
if (large.length !== units || large.length <= pathBytes) {
  throw new Error('Constructed path must exceed the path budget in code units');
}
// Each é takes two UTF-8 bytes. The host checks that those bytes cannot fit in the remaining heap.
observe(2 * large.length);

let caught = false;
try {
  path.posix.normalize(large);
} catch (error) {
  if (!(error instanceof RangeError) || error.code !== 'ERR_QAPLET_LIMIT') throw error;
  caught = true;
}
if (!caught || path.posix.normalize('/a/../b') !== '/b') {
  throw new Error('Large path preflight remains recoverable in a finite heap');
}
observe();
