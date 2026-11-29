import process from 'node:process';
import { writeFileSync } from 'node:fs';

const route = process.argv[2];
const timer = route === 'unref' ? null : setTimeout(() => process.exit(91), 30000);
process.once('beforeExit', () => process.stdout.write('signals:beforeExit\n'));
process.on('exit', () => writeFileSync(process.argv[3], 'signals:exit\n'));
const receive = (expected, number) => function (signal, signum) {
  if (signal !== expected || signum !== number || this !== process || arguments.length !== 2)
    throw new Error('signal callback shape');
  process.stdout.write(`signals:received ${signal}\n`);
  if (route !== 'once') finish();
};

function finish() {
  clearTimeout(timer);
  if (route === 'raw') {
    process.stdin.pause();
    process.stdin.setRawMode(false);
  }
}

if (!['default', 'default-raw', 'busy-default'].includes(route)) {
  process.once('SIGINT', receive('SIGINT', 2));
  process.once('SIGTERM', receive('SIGTERM', 15));
}
if (route === 'raw' || route === 'default-raw') {
  process.stdin.setRawMode(true);
  process.stdin.on('data', chunk => {
    if (chunk.length !== 1 || chunk[0] !== 3) throw new Error('raw byte');
    process.stdout.write('signals:raw 03\n');
  });
}
process.stdout.write('signals:ready\n', () => {
  if (route.startsWith('busy-')) writeFileSync(process.argv[3] + '.busy', 'busy\n');
  if (route === 'busy-default') while (true) {}
  if (route === 'busy-listener') {
    const until = performance.now() + 300;
    while (performance.now() < until) {}
    process.stdout.write('signals:busy-complete\n');
  }
});
