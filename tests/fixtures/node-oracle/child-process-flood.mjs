import childProcess, { spawn, ChildProcess } from 'node:child_process';
import { createRequire, isBuiltin } from 'node:module';
import { Readable, Writable } from 'node:stream';

const require = createRequire(import.meta.url);
if (!isBuiltin('child_process') || !isBuiltin('node:child_process') ||
    require('child_process') !== childProcess || require('node:child_process').spawn !== spawn) {
  throw Error('child_process builtin identity');
}

const [file, ...args] = process.argv.slice(2);
const child = spawn(file, args);
if (!(child instanceof ChildProcess) || !(child.stdin instanceof Writable) ||
    !(child.stdout instanceof Readable) || !(child.stderr instanceof Readable)) {
  throw Error('default child pipe identity');
}

let bytes = 0;
let errors = '';
const observed = new Set();
child.on('spawn', () => observed.add('spawn'));
child.on('error', error => { throw error; });
child.stdout.on('data', chunk => {
  if (!observed.has('spawn')) throw Error('stdout before spawn');
  for (const byte of chunk) {
    if (byte !== bytes % 256) throw Error('stdout sequence at ' + bytes);
    ++bytes;
  }
});
child.stdout.on('end', () => observed.add('stdout EOF'));
child.stderr.on('data', chunk => {
  if (!observed.has('spawn')) throw Error('stderr before spawn');
  errors += chunk.toString();
});
child.stderr.on('end', () => observed.add('stderr EOF'));
child.on('exit', (code, signal) => {
  if (!observed.has('spawn') || code !== 37 || signal !== null) throw Error('native exit');
  observed.add('exit');
});
child.on('close', (code, signal) => {
  if (code !== 37 || signal !== null || bytes !== 1048576 || errors !== 'RD' ||
      !observed.has('stdout EOF') || !observed.has('stderr EOF') || !observed.has('exit')) {
    throw Error('close before output, EOF, or exit');
  }
  observed.add('close');
  process.stdout.write('spawn flood: both outputs, exit 37, EOF, close\n');
});
process.on('exit', () => {
  if (!observed.has('close')) process.exitCode = 1;
});
