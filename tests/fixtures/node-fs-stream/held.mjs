import fs from 'node:fs';
import { onEvent } from 'qaplet:events';
import { observe, mode } from 'host:file-streams';

const aborting = mode === 'abort';
const guard = fs.openSync('guard.txt', 'r');
const controller = new AbortController();
const options = { highWaterMark: 8, signal: controller.signal };
const active = aborting ? fs.createReadStream(undefined, { ...options, fd: fs.openSync('held.fifo', 'r') }) :
  (await fs.promises.open('held.fifo')).createReadStream(options);
const idle = fs.createReadStream(undefined, { fd: guard, highWaterMark: 0 });
const forbidden = () => observe(-1);

if (!aborting) {
  active.on('data', forbidden);
  for (const stream of [active, idle]) {
    stream.on('error', forbidden);
    stream.on('close', forbidden);
  }
  process.on('beforeExit', forbidden);
  process.on('exit', forbidden);
}

const idleClosed = new Promise((resolve, reject) => {
  idle.on('error', reject);
  idle.on('close', () => { observe(0); resolve(); });
});
const activeClosed = new Promise((resolve, reject) => {
  let aborted = false;
  active.on('data', () => reject(new Error('Retired file read reached application data handler')));
  active.on('error', error => {
    if (error.name !== 'AbortError' || error.code !== 'ABORT_ERR' || error.cause !== 'held read')
      reject(error);
    else aborted = true;
  });
  active.on('close', () => {
    if (!aborted) reject(new Error('Abort close overtook the error'));
    else resolve();
  });
});

onEvent(() => {
  if (mode === 'failed-held') {
    process.nextTick(function exhaustDispatches() { process.nextTick(exhaustDispatches); });
    return;
  }
  if (!aborting) { forbidden(); return; }
  controller.abort('held read');
  idle.destroy();
  observe(2);
});
active.resume();
observe(1);
await Promise.all([idleClosed, activeClosed]);
observe(3);
