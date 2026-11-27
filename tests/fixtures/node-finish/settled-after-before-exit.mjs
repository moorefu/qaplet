import { appendFileSync } from 'node:fs';
const mark = value => appendFileSync(process.argv[1] + '.trace', value + '\n');
let resolve;
const entry = new Promise(done => { resolve = done; });
process.on('beforeExit', code => {
  mark('before:' + code + ':' + process.exitCode);
  queueMicrotask(resolve);
});
process.on('exit', code => mark('exit:' + code + ':' + process.exitCode));
await entry;
mark('settled');
