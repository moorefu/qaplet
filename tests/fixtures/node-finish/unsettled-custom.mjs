import { appendFileSync } from 'node:fs';
const mark = value => appendFileSync(process.argv[1] + '.trace', value + '\n');
process.exitCode = '-1';
process.on('beforeExit', code => mark('before:' + code + ':' + process.exitCode));
process.on('exit', code => mark('exit:' + code + ':' + process.exitCode));
await new Promise(() => {});
mark('settled');
