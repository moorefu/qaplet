import { appendFileSync } from 'node:fs';
let idle = 0;
const mark = value => appendFileSync(process.argv[1] + '.trace', value + '\n');
process.on('beforeExit', code => {
  mark('before:' + ++idle + ':' + code);
  if (idle === 1) {
    process.exitCode = '-1';
    process.nextTick(() => mark('tick'));
    queueMicrotask(() => {
      mark('microtask');
      setImmediate(() => mark('immediate'));
    });
  } else {
    setTimeout(() => mark('unref'), 100).unref();
  }
});
process.on('exit', code => {
  mark('exit:' + code + ':' + process.exitCode);
  process.nextTick(() => mark('exit-tick'));
  setImmediate(() => mark('exit-immediate'));
  process.exitCode = undefined;
});
