import fs from 'node:fs';
import { arm, late } from 'host:stream-fault';

fs.writeFileSync('failed.txt', 'fixture');
const stream = fs.createReadStream(undefined, { fd: fs.openSync('failed.txt', 'r') });
stream.on('data', late);
stream.on('close', late);
stream.on('error', late);
queueMicrotask(late);
arm();
try {
  fs.openSync('failed.txt', 'r');
} catch {
  // Recovering a JS exception cannot clear an SDK allocation failure.
}
