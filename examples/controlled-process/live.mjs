// SPDX-License-Identifier: MIT
// Run as a source module, a QJB or a compiled application. No external worker.
import process from 'node:process';
import { startTask } from './task.mjs';

const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));

async function worker() {
  const write = (stream, bytes) => new Promise((resolve, reject) => {
    stream.write(bytes, error => error ? reject(error) : resolve());
  });
  const encoder = new TextEncoder();
  const out = encoder.encode('progress 1/2 ✓\n');
  const err = encoder.encode('note 📝\n');
  // Intentionally split both UTF-8 sequences between writes.
  await write(process.stdout, out.subarray(0, -3));
  await write(process.stderr, err.subarray(0, -3));
  await sleep(150);
  await write(process.stdout, out.subarray(-3));
  await write(process.stderr, err.subarray(-3));
  await sleep(200);
  await write(process.stdout, encoder.encode('progress 2/2 ✓\n'));
  // A finite fallback if the controlling task exits unexpectedly.
  if (process.argv[3] === 'cancel') await sleep(10000);
}

async function supervise(cancel) {
  const control = new AbortController();
  const [executable, entry] = process.argv;
  const args = entry === executable ? [] : ['run', '--compat=node', entry, '--'];
  args.push('worker', cancel ? 'cancel' : 'finish');
  // Linux hosts without a registered APE loader can run the same Fat APE via Bash.
  const windows = process.platform === 'win32';
  const streams = {
    stdout: { decoder: new TextDecoder('utf-8', { fatal: true }), text: '', chunks: 0 },
    stderr: { decoder: new TextDecoder('utf-8', { fatal: true }), text: '', chunks: 0 }
  };
  const task = startTask(windows ? executable : '/bin/bash', windows ? args : [executable, ...args], {
    signal: control.signal, timeout: 5000, graceMs: 0, tailBytes: 64,
    onOutput(name, bytes) {
      const state = streams[name];
      ++state.chunks;
      const text = state.decoder.decode(bytes, { stream: true });
      if (text) console.log(JSON.stringify({ stream: name, text }));
      // This fixture emits three short lines. Bound the accumulator separately.
      if (state.text.length + text.length > 64) throw Error('Unexpected worker output');
      state.text += text;
      if (cancel && streams.stdout.text.endsWith('2/2 ✓\n') && streams.stderr.text.endsWith('📝\n'))
        control.abort();
    }
  });
  const result = await task.done;
  if (result.error) throw result.error;
  for (const state of Object.values(streams)) state.text += state.decoder.decode();
  const valid = cancel ? result.reason === 'aborted' && result.forced :
    result.reason === 'exit' && result.code === 0;
  if (!valid || !result.groupCleanup ||
      streams.stdout.text !== 'progress 1/2 ✓\nprogress 2/2 ✓\n' || streams.stderr.text !== 'note 📝\n')
    throw Error('Missing output or unexpected termination: ' + result.reason);
  console.log(JSON.stringify({ reason: result.reason, forced: result.forced,
    cleanup: result.groupCleanup, stdoutChunks: streams.stdout.chunks, stderrChunks: streams.stderr.chunks }));
}

if (process.argv[2] === 'worker') await worker();
else if (process.argv[2] === 'cancel' || process.argv[2] === 'finish')
  await supervise(process.argv[2] === 'cancel');
else throw Error('Expected finish or cancel');
