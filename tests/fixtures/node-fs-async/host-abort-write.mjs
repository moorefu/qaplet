import fs from 'node:fs';
import { onEvent } from 'qaplet:events';
import { observe } from 'host:async-files';

const controller = new AbortController();
onEvent(() => controller.abort('active file write'));
let calls = 0;
await new Promise((resolve, reject) => {
  fs.writeFile('write.fifo', Buffer.alloc(512 * 1024, 113), { signal: controller.signal }, error => {
    if (++calls !== 1) throw new Error('File write callback settled more than once');
    if (error?.name !== 'AbortError' || error.code !== 'ABORT_ERR' || error.cause !== 'active file write') {
      reject(error ?? new Error('Active cancellation did not reject'));
      return;
    }
    observe(3);
    resolve();
  });
});
