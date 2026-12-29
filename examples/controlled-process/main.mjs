// SPDX-License-Identifier: MIT
import process from 'node:process';
import { startTask } from './task.mjs';

let partialLine = false;
function forward(name, chunk) {
  if (name === 'stderr' && chunk.length) partialLine = chunk[chunk.length - 1] !== 10;
  const output = process[name];
  return new Promise((resolve, reject) => {
    output.write(chunk, error => error ? reject(error) : resolve());
  });
}

const [timeout, graceMs, file, ...args] = process.argv.slice(2);
if (!file || !/^\d+$/.test(timeout) || !/^\d+$/.test(graceMs)) {
  console.error('Expected TIMEOUT_MS GRACE_MS FILE [ARG ...]');
  process.exitCode = 2;
} else {
  const task = startTask(file, args, { timeout: Number(timeout), graceMs: Number(graceMs), onOutput: forward });
  const { code, signal, signalNumber, reason, error, forced, groupCleanup, stdout, stderr } = await task.done;
  console.error((partialLine ? '\n' : '') + JSON.stringify({ code, signal, signalNumber, reason, forced,
    groupCleanup, error: error?.message,
    stdoutBytes: stdout.bytes, stderrBytes: stderr.bytes }));
  process.exitCode = reason === 'timeout' ? 124 : error || signal || signalNumber ? 1 : code;
}
