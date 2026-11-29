import { Readable, Writable, finished } from 'node:stream';
import promises, { pipeline, finished as waitForFinish } from 'node:stream/promises';
import { appendFileSync, writeFileSync } from 'node:fs';

const trace = [];
const bytes = 'bytes.txt';
let serial = 0;

function streams(label) {
  const source = new Readable({
    read() { if (serial++ === 0) this.push('first\n'); },
    destroy(error, done) { process.nextTick(() => { trace.push([label, 'source destroy']); done(error); }); },
  });
  const destination = new Writable({
    write(chunk, encoding, done) { appendFileSync(bytes, chunk); done(); },
    destroy(error, done) { process.nextTick(() => { trace.push([label, 'destination destroy']); done(error); }); },
  });
  return { source, destination };
}

function outcome(error, reason) {
  return [error.name, error.constructor.name, error instanceof Error, error.code, error.cause === reason];
}

const reason = { reason: 'cancel' };
const tick = () => new Promise(resolve => process.nextTick(resolve));

async function main() {
  trace.push(['ES module identity', promises.pipeline === pipeline, promises.finished === waitForFinish]);
  const failed = streams('pipeline');
  const stop = new AbortController();
  const result = pipeline(failed.source, failed.destination, { signal: stop.signal });
  process.nextTick(() => stop.abort(reason));
  try { await result; }
  catch (error) {
    trace.push(['pipeline aborted', outcome(error, reason), failed.source.destroyed,
      failed.destination.destroyed, failed.source.closed, failed.destination.closed]);
  }

  const kept = streams('finished');
  const stopWaiting = new AbortController();
  kept.source.pipe(kept.destination);
  const waited = waitForFinish(kept.destination, { signal: stopWaiting.signal });
  const callback = new Promise(resolve => {
    finished(kept.destination, { signal: stopWaiting.signal }, error => {
      trace.push(['callback wait aborted', outcome(error, reason), kept.destination.destroyed]);
      resolve();
    });
  });
  stopWaiting.abort(reason);
  try { await waited; }
  catch (error) {
    trace.push(['promise wait aborted', outcome(error, reason), kept.destination.destroyed,
      kept.destination.listenerCount('error')]);
  }
  await callback;
  kept.source.push('second\n');
  kept.source.push(null);
  await waitForFinish(kept.destination, { cleanup: true });
  trace.push(['wait resumed', kept.destination.writableFinished]);

  const notStarted = streams('already aborted');
  const already = AbortSignal.abort(reason);
  const pending = waitForFinish(notStarted.destination, { signal: already });
  trace.push(['pre-abort returned', notStarted.destination.destroyed, notStarted.destination.listenerCount('error')]);
  try { await pending; }
  catch (error) { trace.push(['pre-abort rejected', outcome(error, reason), notStarted.destination.destroyed]); }
  notStarted.source.destroy();
  notStarted.destination.destroy();
  await tick();
  writeFileSync('result.json', JSON.stringify(trace) + '\n');
}

main();
