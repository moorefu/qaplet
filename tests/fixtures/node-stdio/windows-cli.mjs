// SPDX-License-Identifier: MIT
// Windows CLI regressions #16 and #17. Use the normal process and stream APIs.
import { execFile } from 'node:child_process';
import { createInterface } from 'node:readline/promises';

const mode = process.argv[2];
const write = text => new Promise((resolve, reject) => {
  process.stdout.write(text, error => error ? reject(error) : resolve());
});
const child = () => new Promise((resolve, reject) => {
  execFile(process.env.SystemRoot + '\\System32\\hostname.exe', [], (error, stdout) => {
    if (error) reject(error);
    else if (!stdout.trim()) reject(new Error('missing child output'));
    else resolve();
  });
});

if (mode === 'eof') {
  if (process.stdin.isTTY) throw new Error('NUL reported as TTY');
  for await (const chunk of process.stdin) throw new Error('expected EOF');
} else if (mode !== 'control') {
  if (!process.stdin.isTTY || !process.stdout.isTTY || !process.stderr.isTTY)
    throw new Error('expected a Windows console');
  if (mode === 'log') console.log('x');
  else if (mode === 'wait') await write('x\n');
  else if (mode === 'menu' || mode === 'destroy') {
    const rl = createInterface({ input: process.stdin, output: process.stdout });
    const answer = await rl.question('question> ');
    rl.close();
    if (answer !== '1') throw new Error('wrong answer');
    if (mode === 'destroy') process.stdin.destroy();
    await write('\n');
  } else throw new Error('unexpected mode');
}
await child();
await write('windows-cli-pass\n');
