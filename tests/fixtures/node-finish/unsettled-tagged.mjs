import {appendFileSync} from 'node:fs';
let unavailable;
try { await import('node:qaplet-missing-fixture'); }
catch (error) { unavailable = error; }
process.on('exit', code => {
  appendFileSync('events.log', String(code));
  process.exitCode = 0;
  throw unavailable;
});
await new Promise(() => {});
