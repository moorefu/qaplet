import { spawn } from 'node:child_process';

const [file, ...args] = process.argv.slice(2);
const signals = process.platform === 'win32' ? ['SIGKILL'] : ['SIGTERM', 'SIGKILL'];
let completed = 0;

for (const signal of signals) {
  const child = spawn(file, args);
  let exited = false;
  child.on('error', error => { throw error; });
  child.stdout.once('data', chunk => {
    if (chunk.toString() !== 'R' || !child.kill(signal) || !child.killed) throw Error('signal request');
  });
  child.on('exit', (code, actual) => {
    if (code !== null || actual !== signal || child.signalCode !== signal) throw Error('actual signal status');
    exited = true;
  });
  child.on('close', (code, actual) => {
    if (!exited || code !== null || actual !== signal || child.kill(signal)) throw Error('exited child signal');
    if (++completed === signals.length) process.stdout.write('spawn signal: ' + signals.join(',') + '\n');
  });
}
process.on('exit', () => {
  if (completed !== signals.length) process.exitCode = 1;
});
