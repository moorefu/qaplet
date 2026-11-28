import { open } from 'node:fs/promises';
import { observe } from 'host:async-files';

const file = await open('held.fifo', 'r');
const reading = file.read(Buffer.alloc(8), 0, 8, null);
const closing = file.close();
observe(file.fd);
await reading;
observe(-1);
await closing;
