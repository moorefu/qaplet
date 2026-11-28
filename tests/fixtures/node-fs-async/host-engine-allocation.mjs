import { open } from 'node:fs/promises';
import { observe, crossed } from 'host:async-file-faults';

const file = await open('engine-refused.txt', 'w+');
observe(file.fd);
try { 'x'.repeat(100 * 1024 * 1024); } catch {}
crossed();
