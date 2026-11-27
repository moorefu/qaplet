import { observe } from 'host:timer-gc';
import { Buffer } from 'node:buffer';

const mib = 1024 * 1024;
globalThis.owned = Buffer.alloc(2 * mib, 31);
await Promise.resolve();
observe('baseline');

function scheduleUnretained(done) {
  const bytes = Buffer.alloc(3 * mib, 17);
  const handle = setTimeout(function (value) {
    if (this !== handle || value[0] !== 17) throw new Error('scheduled timer lost its payload');
    done();
  }, 10, bytes);
}

await new Promise(done => {
  scheduleUnretained(done);
  queueMicrotask(() => observe('active'));
});
observe('collected');

let finish;
function scheduleRetained() {
  const bytes = Buffer.alloc(3 * mib, 42);
  const handle = setTimeout(function (value) {
    if (this !== handle || value[0] !== 42) throw new Error('retained timer lost its payload');
    finish();
  }, 1, bytes);
  globalThis.retained = handle;
}

await new Promise(done => {
  finish = done;
  scheduleRetained();
});
observe('retained');
await new Promise(done => {
  finish = done;
  globalThis.retained.refresh();
});
observe('refreshed');
delete globalThis.retained;
await Promise.resolve();
observe('released');
