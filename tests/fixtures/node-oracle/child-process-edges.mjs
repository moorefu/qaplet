import { spawn } from 'node:child_process';

const [mode, file, ...args] = process.argv.slice(2);
const child = spawn(file, args);
let complete = false;

function pass() {
  complete = true;
  process.stdout.write('spawn edge: ' + mode + '\n');
}

if (mode === 'missing') {
  const expected = process.platform === 'win32' ? -4058 : -2;
  let failed = false;
  child.on('spawn', () => { throw Error('missing executable spawned'); });
  child.on('exit', () => { throw Error('missing executable exited'); });
  child.on('error', error => {
    if (!(error instanceof Error) || error.code !== 'ENOENT' || error.errno !== expected ||
        error.syscall !== 'spawn ' + file || error.path !== file || String(error.spawnargs) !== String(args)) {
      throw Error('native spawn error fields');
    }
    failed = true;
  });
  child.on('close', (code, signal) => {
    if (!failed || code !== expected || signal !== null) throw Error('startup error order');
    pass();
  });
} else if (mode === 'eof') {
  let ended = 0, exited = false;
  function eof() {
    if (exited) throw Error('EOF arrived after exit');
    if (++ended === 2) child.stdin.end();
  }
  child.stdout.on('end', eof).resume();
  child.stderr.on('end', eof).resume();
  child.on('error', error => { throw error; });
  child.on('exit', () => { exited = true; });
  child.on('close', (code, signal) => {
    if (ended !== 2 || !exited || code !== 37 || signal !== null) throw Error('early EOF order');
    pass();
  });
} else {
  let callback = false, emitted = false;
  function check(error) {
    if (error?.code !== 'EPIPE' || typeof error.errno !== 'number' || error.syscall !== 'write') {
      throw Error('native EPIPE fields: ' + error?.code);
    }
    if (callback && emitted && !child.kill('SIGKILL')) throw Error('broken-input child was not alive');
  }
  child.on('error', error => { throw error; });
  child.stdin.on('error', error => { emitted = true; check(error); });
  child.stdout.once('data', ready => {
    if (ready.toString() !== 'R') throw Error('child not ready');
    child.stdin.write(Buffer.from([90]), error => { callback = true; check(error); });
  });
  child.on('close', (code, signal) => {
    if (!callback || !emitted || code !== null || signal !== 'SIGKILL') throw Error('EPIPE termination order');
    pass();
  });
}
process.on('exit', () => { if (!complete) process.exitCode = 1; });
