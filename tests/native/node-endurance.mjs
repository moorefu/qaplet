// SPDX-License-Identifier: MIT
import { spawn } from 'node:child_process';
import { createReadStream, createWriteStream } from 'node:fs';
import { resolve } from 'node:path';
import { pipeline } from 'node:stream/promises';
import { onEvent } from 'qaplet:events';
import { mark } from 'host:endurance';

const [identity, command, ...args] = process.argv;
const application = Number(identity);
const slots = 8;
const payloadBytes = 32;
let next = 0;
let settle;
let busy = false;
const root = new Promise(resolveRoot => { settle = resolveRoot; });

function require(condition, contract) {
  if (!condition) throw new Error(contract);
}

function childRoundTrip(sequence) {
  return new Promise((resolveChild, reject) => {
    const child = spawn(command, args, { stdio: ['pipe', 'pipe', 'ignore'] });
    child.on('error', reject);
    child.stdin.on('error', reject);
    child.stdout.on('error', reject);
    child.stdout.setEncoding('utf8');
    let output = '';
    child.stdout.on('data', chunk => { output += chunk; });
    child.on('close', (code, signal) => {
      if (code === 0 && signal === null && output === 'child\n') {
        mark('child', application, sequence);
        resolveChild();
      } else reject(new Error('child output, exit code or signal'));
    });
    mark('child-pid', application, child.pid);
    child.stdin.end();
  });
}

async function fileRoundTrip(sequence, errorCase) {
  if (errorCase) {
    const path = resolve('missing.bin');
    try {
      await pipeline(createReadStream(path, { highWaterMark: 128 }), createWriteStream('output.bin', { highWaterMark: 128 }));
    } catch (error) {
      require(error instanceof Error && error.code === 'ENOENT' &&
              error.syscall === 'open' && error.path === path &&
              error.errno === (process.platform === 'win32' ? -4058 : -2),
              'missing file error fields');
      mark('file-error', application, sequence);
      return;
    }
    throw new Error('expected missing file error');
  }
  await pipeline(createReadStream('input.bin', { highWaterMark: 128 }), createWriteStream('output.bin', { highWaterMark: 128 }));
  mark('file', application, sequence);
}

async function mixed(sequence, errorCase) {
  await Promise.all([
    childRoundTrip(sequence),
    fileRoundTrip(sequence, errorCase),
    new Promise(resolveTimer => setTimeout(() => {
      mark('timer', application, sequence);
      resolveTimer();
    }, 1)),
    new Promise((resolveWrite, reject) => {
      process.stdout.write('stdio\n', error => {
        if (error) return reject(error);
        mark('stdio', application, sequence);
        resolveWrite();
      });
    }),
  ]);
  busy = false;
  mark('batch', application, sequence);
}

onEvent(({ type, token, payload }) => {
  require(!busy && token === BigInt(next) &&
          payload.length === payloadBytes &&
          payload.every((byte, i) => byte === ((next + i) & 255)),
          'copied FIFO payload or sequence');
  const slot = next++ % slots;
  if (type === 255) {
    require(slot === 0, 'finish at the batch boundary');
    mark('finish', application, Number(token));
    settle();
    return;
  }
  require(type === slot || (slot === slots - 1 && type === slots), 'event order');
  if (slot === slots - 1) {
    busy = true;
    // A returned promise is ignored by onEvent. A rejected batch must fail the app.
    mixed(Number(token), type === slots).catch(error => { throw error; });
  }
});
process.on('beforeExit', code => {
  require(code === 0, 'beforeExit code');
  mark('beforeExit', application, next);
});
process.on('exit', code => {
  require(code === 0, 'exit code');
  mark('exit', application, next);
});
mark('ready', application, 0);
await root;
