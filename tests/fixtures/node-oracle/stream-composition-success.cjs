'use strict';
const stream = require('node:stream');
const promises = require('stream/promises');
const { writeFileSync } = require('node:fs');
const { Readable, Writable, PassThrough, pipeline, finished } = stream;

const events = ['end', 'finish', 'error', 'close'];
const listeners = stream => events.map(event => stream.listenerCount(event));
const source = () => new Readable({ read() { this.push('a'); this.push('b'); this.push(null); } });
const sink = trace => new Writable({
  highWaterMark: 1,
  write(chunk, encoding, done) {
    trace.push(['write', chunk.toString(), encoding]);
    process.nextTick(done);
  },
});

async function main() {
  const trace = [];
  const input = source(), output = sink(trace);
  await new Promise((resolve, reject) => {
    const cleanup = finished(output, function (...args) {
      trace.push(['finished callback', args.length, this === output, output.writableFinished, output.closed]);
      cleanup();
    });
    const returned = pipeline([input, new PassThrough(), output], error => {
      if (error) reject(error);
      else {
        trace.push(['pipeline callback', returned === output, input.readableEnded, output.writableFinished]);
        resolve();
      }
    });
  });

  for (const cleanup of [undefined, true]) {
    const output = new Writable({ write(chunk, encoding, done) { done(); } });
    const removed = [];
    output.on('removeListener', event => removed.push(event));
    const waiting = promises.finished(output, { cleanup });
    trace.push(['finished listening', cleanup ?? false, listeners(output)]);
    output.end('data');
    await waiting;
    trace.push(['finished fulfilled', cleanup ?? false, listeners(output), output.closed, removed]);
  }

  const excluded = source();
  let excludedDone = false;
  const onlyReadableSide = promises.finished(excluded, { readable: false, cleanup: true }).then(() => {
    excludedDone = true;
  });
  await new Promise(resolve => setImmediate(resolve));
  trace.push(['unused side excluded', excludedDone, listeners(excluded)]);
  excluded.resume();
  await onlyReadableSide;
  trace.push(['unused side observed end', excluded.readableEnded, listeners(excluded)]);

  for (const buffered of [false, true]) {
    const input = new Readable({ autoDestroy: false, read() {} });
    if (buffered) input.push('held');
    input.push(null);
    const settlements = [];
    const cleanup = finished(input, function (...args) {
      settlements.push(['callback', args.length, this === input]);
    });
    const waited = promises.finished(input).then(() => settlements.push(['promise']));
    await new Promise(resolve => setImmediate(resolve));
    trace.push(['finished paused EOF', buffered, input.readableEnded, listeners(input), settlements.slice()]);
    input.resume();
    await waited;
    await new Promise(resolve => setImmediate(resolve));
    cleanup();
    trace.push(['finished paused EOF cleanup', buffered, input.readableEnded, listeners(input), settlements]);
  }

  for (const [mode, end] of [['callback', true], ['promise', true], ['promise', false]]) {
    const output = new PassThrough();
    let data = '';
    output.on('data', chunk => { data += chunk.toString(); });
    if (mode === 'callback') {
      await new Promise((resolve, reject) => pipeline(source(), output, error => {
        if (error) reject(error);
        else resolve();
      }));
    } else {
      await promises.pipeline(source(), output, { end });
    }
    const late = new Error('late');
    let lateError;
    try { output.emit('error', late); }
    catch (error) { lateError = error; }
    trace.push(['readable pipeline destination', mode, end, data, output.writableFinished, listeners(output),
      lateError === late]);
    if (!end) {
      output.end();
      await promises.finished(output, { cleanup: true });
    }
  }

  const keptOpen = sink(trace);
  trace.push(['promises identity', stream.promises === promises, promises === require('node:stream/promises')]);
  const value = await promises.pipeline(source(), keptOpen, { end: false });
  trace.push(['pipeline end option', value === undefined, keptOpen.writableEnded]);
  keptOpen.end();
  await promises.finished(keptOpen, { cleanup: true });
  trace.push(['manual destination end', keptOpen.writableFinished]);
  writeFileSync('result.json', JSON.stringify(trace) + '\n');
}

main();
