import { writeFile } from 'node:fs/promises';
import { arm, crossed } from 'host:async-file-faults';

arm();
try { await writeFile('native-refused.txt', 'no filesystem call'); } catch {}
crossed();
