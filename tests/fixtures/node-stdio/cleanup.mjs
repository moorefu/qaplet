import { appendFileSync, readFileSync } from 'node:fs';

const [, , mode, exitCode] = process.argv;
const forbidden = () => appendFileSync('delivery.log', 'forbidden\n');
process.once('exit', () => appendFileSync('delivery.log', 'exit\n'));
let exiting = false;
if (mode === 'budget') {
  process.stdout.write('QAPLET-STDIO-BUDGET\n', error => {
    if (exiting) forbidden();
    if (error) throw error;
  });
} else if (mode === 'sync-pipe') {
  process.stdin.on('data', forbidden);
} else {
  throw new Error('unknown standard stream case');
}

async function awaitExitGate() {
  while (true) {
    try {
      readFileSync('allow-exit');
      break;
    } catch (error) {
      if (error.code !== 'ENOENT') throw error;
      await new Promise(resolve => setTimeout(resolve, 5));
    }
  }
  exiting = true;
  process.exit(Number(exitCode));
}
awaitExitGate();
