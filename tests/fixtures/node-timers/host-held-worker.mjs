import { mark, stop } from 'host:timer-worker';
import { Buffer } from 'node:buffer';
import { onEvent } from 'qaplet:events';
import { submit } from 'qaplet:work';

onEvent(() => {
  const payload = Buffer.alloc(3 * 1024 * 1024, 42);
  globalThis.timer = setTimeout(function (value) {
    if (this !== globalThis.timer || value[0] !== 42) {
      throw new Error('timer receiver or payload');
    }
    try {
      stop();
    } finally {
      globalThis.forbidden = new Uint8Array(8 * 1024 * 1024);
      mark('timer cleanup');
    }
  }, 1, payload);
});

const input = new Uint8Array([17]);
const task = submit('held', input);
input[0] = 99;
task.promise.then(() => mark('work fulfilled'), () => mark('work rejected'));
mark('submitted');
await new Promise(() => {});
