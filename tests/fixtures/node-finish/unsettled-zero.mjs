import { appendFileSync } from 'node:fs';
const mark = value => appendFileSync(process.argv[1] + '.trace', value + '\n');
process.on('exit', code => {
  mark('exit:' + code + ':' + process.exitCode);
  process.exitCode = 0;
});
await new Promise(() => {});
mark('settled');
