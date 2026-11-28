/* SPDX-License-Identifier: MIT */
'use strict';
const {writeFileSync} = require('node:fs');
const {Writable} = require('node:stream');

const turn = () => new Promise(resolve => setImmediate(resolve));
const check = (condition, message) => { if (!condition) throw Error(message); };

async function finalError(autoDestroy, synchronous) {
  const trace = [];
  const original = Object.assign(new TypeError('final'), {code: 'E_FINAL'});
  const receive = (event, error) => {
    check(error === original, event + ' must receive the original error');
    trace.push(event);
  };
  let complete;
  const stream = new Writable({
    autoDestroy,
    final(done) {
      trace.push('final');
      if (synchronous) done(original);
      else complete = done;
    },
    destroy(error, done) {
      receive('destroy', error);
      done(error);
    },
  });
  stream.on('prefinish', () => trace.push('prefinish'));
  stream.on('finish', () => trace.push('finish'));
  stream.on('close', () => trace.push('close'));
  trace.push('before end');
  let returned, thrown;
  try { returned = stream.end(error => receive('end callback', error)); }
  catch (error) { thrown = error; }
  if (thrown) receive('end threw', thrown);
  else {
    check(returned === stream, 'end must return the stream');
    trace.push('after end');
  }
  // The listener is installed after end returns so synchronous delivery
  // would throw without it instead of completing the call.
  stream.on('error', error => receive('error', error));
  if (!synchronous) {
    trace.push('before completion');
    complete(original);
    trace.push('after completion');
  }
  await turn();
  check(stream.errored === original && stream.destroyed === autoDestroy &&
    stream.closed === autoDestroy && !stream.writableFinished, 'final error state');
  return trace;
}

async function abortFinal() {
  const trace = [];
  const controller = new AbortController();
  const reason = Error('abort reason');
  let complete, original;
  const receive = (event, error) => {
    check(error.name === 'AbortError' && error.code === 'ABORT_ERR' && error.cause === reason,
      event + ' must receive an AbortError with the signal reason');
    original ??= error;
    check(error === original, event + ' must receive the same AbortError');
    trace.push(event);
  };
  const stream = new Writable({
    autoDestroy: false,
    signal: controller.signal,
    final(done) { trace.push('final'); complete = done; },
    destroy(error, done) { receive('destroy', error); done(error); },
  });
  stream.on('error', error => receive('error', error));
  for (const event of ['drain', 'prefinish', 'finish', 'close']) stream.on(event, () => trace.push(event));
  stream.end(error => receive('end callback', error));
  trace.push('after end');
  controller.abort(reason);
  trace.push('after abort');
  await turn();
  check(stream.errored === original && stream.destroyed && stream.closed && !stream.writableFinished,
    'abort state before late completion');
  trace.push('before completion');
  complete();
  trace.push('after completion');
  await turn();
  return trace;
}

async function throwAfterClose() {
  const trace = [];
  let complete;
  const original = Error('write callback threw');
  const stream = new Writable({
    write(chunk, encoding, done) { trace.push(['write', chunk.toString()]); complete = done; },
  });
  stream.on('close', () => trace.push(['close', stream.writableLength]));
  for (const event of ['drain', 'finish', 'error']) stream.on(event, () => trace.push(event));
  stream.write('abc', error => {
    check(error == null, 'active write completed successfully');
    trace.push('active callback');
    throw original;
  });
  stream.write('de', () => trace.push('queued callback'));
  stream.destroy();
  await turn();
  trace.push(['before completion', stream.writableLength]);
  let thrown;
  try { complete(); } catch (error) { thrown = error; }
  check(thrown === original, 'write completion must propagate the callback exception');
  trace.push(['after completion', stream.writableLength]);
  await turn();
  return trace;
}

async function run() {
  const [scenario, output] = process.argv.slice(2);
  let trace;
  if (scenario === 'abort-final') trace = await abortFinal();
  else if (scenario === 'throw-after-close') trace = await throwAfterClose();
  else {
    const [timing, retirement] = scenario.split('-');
    trace = await finalError(retirement === 'destroy', timing === 'sync');
  }
  writeFileSync(output, JSON.stringify(trace));
}

run();
