import fs from 'node:fs';
import { onEvent } from 'qaplet:events';
import { observe, stopping } from 'host:file-streams';

const source = fs.openSync('held.fifo', 'r');
const guard = fs.openSync('held.fifo', 'r');
const controller = new AbortController();
const active = fs.createReadStream(undefined, { fd: source, highWaterMark: 8, signal: controller.signal });
const idle = fs.createReadStream(undefined, { fd: guard, highWaterMark: 0 });

const idleClosed = new Promise((resolve, reject) => {
  idle.on('error', reject);
  idle.on('close', () => { observe(2); resolve(); });
});
const activeClosed = new Promise((resolve, reject) => {
  active.on('data', () => reject(new Error('Retired file read reached application data handler')));
  active.on('error', error => {
    if (error.name !== 'AbortError' || error.code !== 'ABORT_ERR' || error.cause !== 'held read')
      reject(error);
    else observe(3);
  });
  active.on('close', () => { observe(4); resolve(); });
});

onEvent(() => {
  if (stopping) throw new Error('Stop unexpectedly delivered a host event');
  controller.abort('held read');
  idle.destroy();
});
active.resume();
observe(1);
await Promise.all([idleClosed, activeClosed]);
