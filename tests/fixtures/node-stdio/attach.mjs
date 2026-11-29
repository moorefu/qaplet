import { sample } from 'host:stdio';
import { onEvent } from 'qaplet:events';

const stdout = process.stdout;
const data = Buffer.from([0x41, 0, 0xc3, 0xa9, 0xff, 10]);
let completed = 0;
let events = 0;
onEvent(() => { events++; });
sample(2);
const species = Object.getOwnPropertyDescriptor(Promise, Symbol.species);
Object.defineProperty(Promise, Symbol.species, {configurable: true, get() { throw new Error('guest species'); }});
try {
  stdout.write(data, error => {
    if (error) throw error;
    if (++completed !== 1) throw new Error('first callback order');
  });
} finally {
  Object.defineProperty(Promise, Symbol.species, species);
}
data.fill(0x78);
stdout.write('B\n', error => {
  if (error) throw error;
  if (++completed !== 2) throw new Error('second callback order');
});
try {
  stdout.write('rejected', () => sample(99));
  throw new Error('operation budget exceeded');
} catch (error) {
  if (!(error instanceof RangeError) || error.code !== 'ERR_QAPLET_LIMIT') throw error;
}
sample(0);
process.once('beforeExit', () => {
  if (completed !== 2 || events !== 1) throw new Error('accepted callbacks missing');
  sample(1);
});
