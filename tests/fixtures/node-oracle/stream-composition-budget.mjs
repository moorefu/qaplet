import { PassThrough, Readable, Writable, finished, pipeline, promises } from 'node:stream';
import { sample } from 'host:composition';

const check = (condition, message) => { if (!condition) throw new Error(message); };
const limited = error => error instanceof RangeError && error.code === 'ERR_QAPLET_LIMIT';
const turn = () => new Promise(resolve => setImmediate(resolve));
sample(0);

const completed = new Readable({ read() { this.push(null); } });
completed.resume();
await promises.finished(completed, { cleanup: true });
const readableDestination = new PassThrough();
readableDestination.resume();
await promises.pipeline(completed, readableDestination);
await turn();
sample(11);
for (const listener of completed.listeners('error')) completed.removeListener('error', listener);
for (const listener of readableDestination.listeners('close')) readableDestination.removeListener('close', listener);
sample(12);

let reads = 0;
const source = new Readable({ read() { reads++; } });
const destination = new Writable({ write(chunk, encoding, done) { done(); } });
const listener = () => {};
destination.on('error', listener).on('error', listener);
sample(1);

let synchronous = true;
await new Promise(resolve => {
  const returned = pipeline(source, destination, error => {
    check(!synchronous && limited(error), 'callback pipeline limit channel');
    check(reads === 0 && !source.destroyed && !destination.destroyed, 'startup rejects before transfer');
    check(source.listenerCount('data') === 0 && destination.listenerCount('error') === 2,
      'failed pipe admission restores only its own listeners');
    sample(1);
    resolve();
  });
  check(returned === destination, 'callback returns original destination');
  synchronous = false;
});

for (let i = 0; i < 2; i++) destination.on('error', listener);
sample(2);
await new Promise(resolve => {
  finished(destination, error => {
    check(limited(error), 'callback finished limit channel');
    sample(2);
    resolve();
  });
});
try { await promises.finished(destination); throw new Error('missing rejection'); }
catch (error) { check(limited(error), 'promise finished limit channel'); }
try { await promises.pipeline([source, ...Array(4).fill(source), destination]); throw new Error('missing rejection'); }
catch (error) { check(limited(error), 'bounded chain length'); }
destination.removeAllListeners('error');
source.destroy();
destination.destroy();
await turn();
sample(3);

const observed = new Readable({ read() {} });
const signals = new AbortController();
const cleanup = finished(observed, { signal: signals.signal }, () => { throw new Error('cleaned callback'); });
cleanup();
sample(9);
signals.abort();
sample(10);
observed.destroy();
await turn();
sample(3);

let writeDone, destroyDone, began;
const ready = new Promise(resolve => { began = resolve; });
const running = new Readable({ read() { this.push('abcd'); this._read = () => {}; } });
const output = new Writable({
  write(chunk, encoding, done) { writeDone = done; began(); },
  destroy(error, done) { destroyDone = () => done(error); },
});
const controller = new AbortController();
const result = promises.pipeline(running, output, { signal: controller.signal });
let rejected = false;
const caught = result.catch(error => {
  check(error.code === 'ABORT_ERR' && error.cause === 'stop', 'abort shape');
  rejected = true;
});
await ready;
sample(4);
controller.abort('stop');
await turn();
check(running.destroyed && output.destroyed && !output.closed && !rejected, 'await pending destroy completion');
sample(5);
destroyDone();
await caught;
check(output.closed && output.writableLength === 4 && rejected, 'logical completion retains active write');
sample(6);
writeDone();
sample(7);
