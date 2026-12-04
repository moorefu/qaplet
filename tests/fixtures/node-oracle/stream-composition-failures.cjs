'use strict';
const { Readable, Writable, Transform, pipeline, finished, promises } = require('node:stream');
const { writeFileSync } = require('node:fs');

const trace = [];
const code = (error, value) => [error?.constructor.name, error?.code, error === value];
const nextTurn = () => new Promise(resolve => setImmediate(resolve));

async function failure(origin) {
  const original = Object.assign(new Error(origin), { code: 'E_' + origin.toUpperCase() });
  const releases = [];
  const destroy = name => function (error, done) {
    process.nextTick(() => { releases.push(name); done(error); });
  };
  const input = new Readable({
    read() {
      if (origin === 'read') this.destroy(original);
      else { this.push('alpha'); if (origin !== 'early') this.push(null); }
      if (origin === 'early') this._read = () => {};
    },
    destroy: destroy('read'),
  });
  const transform = new Transform({
    transform(chunk, encoding, done) {
      if (origin === 'transform') done(original);
      else done(null, chunk);
    },
    destroy: destroy('transform'),
  });
  const output = new Writable({
    write(chunk, encoding, done) {
      if (origin === 'early') this.destroy();
      done(origin === 'write' ? original : undefined);
    },
    destroy: destroy('write'),
  });
  let calls = 0;
  let result;
  if (origin === 'write') {
    try { await promises.pipeline([input, transform, output]); }
    catch (error) { result = error; calls++; }
  } else {
    result = await new Promise(resolve => pipeline(input, transform, output, error => { calls++; resolve(error); }));
  }
  trace.push([origin, code(result, original), releases.slice().sort(),
    [input, transform, output].map(stream => stream.destroyed)]);
  await nextTurn();
  trace.push(['settlements', origin, calls]);
}

async function main() {
  for (const origin of ['read', 'transform', 'write', 'early']) await failure(origin);

  const stream = new Readable({ read() {} });
  const original = Object.assign(new Error('finished'), { code: 'E_FINISHED' });
  const waited = promises.finished(stream, { cleanup: true });
  stream.destroy(original);
  try { await waited; }
  catch (error) { trace.push(['finished error', code(error, original), stream.listenerCount('error')]); }
  const late = new Promise(resolve => {
    const cleanup = finished(stream, error => {
      trace.push(['finished after close', code(error, original), stream.listenerCount('error')]);
      cleanup();
      resolve();
    });
  });
  await late;
  trace.push(['finished removed last listener', stream.listenerCount('error')]);

  for (const buffered of [false, true]) {
    const input = new Readable({ read() {} });
    const settled = new Promise(resolve => finished(input, error => resolve(error?.code ?? null)));
    if (buffered) input.push('unread');
    input.push(null);
    input.destroy();
    trace.push(['close before public end', buffered, await settled, input.readableEnded]);
  }

  try { pipeline(() => {}); }
  catch (error) { trace.push(['pipeline throw', error.constructor.name, error.code]); }
  try { finished(null, () => {}); }
  catch (error) { trace.push(['finished throw', error.constructor.name, error.code]); }
  const invalid = promises.finished(null);
  trace.push(['finished returned Promise', invalid instanceof Promise]);
  try { await invalid; }
  catch (error) { trace.push(['finished rejected', error.constructor.name, error.code]); }
  writeFileSync('result.json', JSON.stringify(trace) + '\n');
}

main();
