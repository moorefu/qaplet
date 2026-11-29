import process from 'node:process';
import { onEvent } from 'qaplet:events';
import { mark } from 'host:signals';

const signal = process.argv[0];
onEvent(event => mark(event.type));
process.on('beforeExit', () => mark(3));
process.on('exit', () => mark(4));
if (signal === 'listen' || signal === 'claim') {
  const timer = setTimeout(() => mark(9), 30000);
  process.once('SIGINT', (name, number) => {
    if (name !== 'SIGINT' || number !== 2) throw new Error('SIGINT identity');
    mark(6);
    if (signal === 'claim') mark(8);
  });
  process.once('SIGTERM', (name, number) => {
    if (name !== 'SIGTERM' || number !== 15) throw new Error('SIGTERM identity');
    mark(7);
    clearTimeout(timer);
  });
}
