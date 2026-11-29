import fs from 'node:fs';
import { onEvent } from 'qaplet:events';
import { observe, stopping } from 'host:file-streams';

const source = fs.openSync('held.fifo', 'r');
const guard = fs.openSync('guard.txt', 'r');
const controller = new AbortController();
const active = fs.createReadStream(undefined, { fd: source, highWaterMark: 8, signal: controller.signal });
const idle = fs.createReadStream(undefined, { fd: guard, highWaterMark: 0 });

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
  if (stopping) throw new Error('Stop unexpectedly delivered a host event');
  controller.abort('held read');
  idle.destroy();
  observe(2);
});
active.resume();
observe(1);
await Promise.all([idleClosed, activeClosed]);
observe(3);
