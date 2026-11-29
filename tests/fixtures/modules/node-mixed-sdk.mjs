// SPDX-License-Identifier: MIT
import { spawn } from 'node:child_process';
import { createReadStream, createWriteStream } from 'node:fs';
import { pipeline } from 'node:stream/promises';
import { onEvent } from 'qaplet:events';
import { submit } from 'qaplet:work';
import { mark } from 'host:mixed';

const [mode, inputPath, outputPath, command, ...args] = process.argv;
const ordinary = mode === 'saturation';
const continuation = () => mark('continuation');
// If any enclosing JS resumes, it cannot reach the Host boundary. The native
// supervisor bounds the observation even if an accepted exit disarms JS deadlines.
const pureJsContinuation = () => { for (;;) {} };

if (!ordinary) {
  const input = new Uint8Array([17]);
  submit('held', input).promise.then(continuation, continuation).finally(continuation);
  input[0] = 99;
}
const child = spawn(command, args, { stdio: ['ignore', 'pipe', 'ignore'] });
child.on('error', error => { throw new Error(`child ${error.code} ${error.syscall} ${error.path}`); });
let output = '';
child.stdout.setEncoding('utf8');
child.stdout.on('data', chunk => { output += chunk; });
child.on('close', (code, signal) => {
  if (!ordinary) return continuation();
  if (code !== 0 || signal !== null || output !== 'child\n') throw new Error('child result');
  mark('child');
});
if (!ordinary) mark(child.pid);
pipeline(createReadStream(inputPath), createWriteStream(outputPath))
  .then(() => mark('file'), error => {
    mark('file');
    if (ordinary) throw new Error(`file ${error.code} ${error.syscall} ${error.path}`);
  });
process.stdout.write('stdio\n', error => {
  mark('stdio');
  if (error) throw error;
});
setTimeout(() => ordinary ? mark('timer') : continuation(), ordinary ? 1 : 30000);
process.once('SIGTERM', (name, number) => {
  if (!ordinary) return continuation();
  if (name !== 'SIGTERM' || number !== 15) throw new Error('signal identity');
  mark('signal');
});
let next = 0;
onEvent(({ type, token, payload }) => {
  if (type !== next || token !== BigInt(1000 + next) || payload.length !== 1024 ||
      !payload.every((byte, i) => byte === ((next + i) & 255))) throw new Error('event copy or order');
  if (!ordinary) {
    mark('claimed');
    Promise.resolve().then(continuation);
    process.nextTick(continuation);
    if (mode === 'strong-exit') {
      try {
        new Promise(() => {
          try {
            process.exit(7);
            for (;;) {}
          } finally {
            for (;;) {}
          }
        }).catch(pureJsContinuation).finally(pureJsContinuation);
      } finally {
        for (;;) {}
      }
      for (;;) {}
    }
    if (mode === 'core-failure') {
      try {
        for (;;) { /* Exhaust the real active execution budget. */ }
      } finally {
        continuation();
      }
    }
    return continuation();
  }
  if (++next === 256) mark('fifo');
});
process.on('beforeExit', () => mark('beforeExit'));
process.on('exit', code => {
  if (code !== (mode === 'strong-exit' ? 7 : 0)) throw new Error('application code');
  mark('exit');
});
mark('ready');
if (!ordinary) await new Promise(() => {}).finally(continuation);
