import fs from 'node:fs';
import { arm, crossed } from 'host:async-file-faults';

const fd = fs.openSync('growth.fifo', 'r');
await new Promise(resolve => {
  arm();
  fs.readFile(fd, resolve);
});
crossed();
