import { spawn } from 'node:child_process';

const [mode, file, ...args] = process.argv.slice(2);
const child = spawn(file, args, { stdio: mode });
const inherited = mode === 'inherit';
const input = [73, 0, 255, 78, 10];
const expectedError = [69, 0, 254, 82];
const out = [], err = [];
let complete = false;

if (inherited) {
  if (child.stdin !== null || child.stdout !== null || child.stderr !== null) throw Error('inherit stream shape');
} else {
  child.stdout.on('data', chunk => { for (const byte of chunk) out.push(byte); });
  child.stderr.on('data', chunk => { for (const byte of chunk) err.push(byte); });
  child.stdin.on('error', error => { throw error; });
  child.stdin.end(Buffer.from(input));
}
child.on('error', error => { throw error; });
child.on('close', (code, signal) => {
  if (code !== 37 || signal !== null) throw Error('child stdio status ' + code + '/' + signal);
  if (!inherited && (String(out) !== String(input) || String(err) !== String(expectedError))) {
    throw Error('binary round trip');
  }
  complete = true;
  process.stdout.write('spawn stdio: ' + mode + '\n');
});
process.on('exit', () => { if (!complete) process.exitCode = 1; });
