// SPDX-License-Identifier: MIT
import {Writable, Duplex} from 'node:stream';

const check = (value, name) => { if (!value) throw Error(name); };
const turn = () => new Promise(resolve => setImmediate(resolve));
const trace = [];
const failure = Error('write failed');

function watch(stream) {
  const state = stream._writableState;
  check(state && state === stream._writableState, 'live writable state');
  const events = [];
  function record(event, error) {
    check(state.length === stream.writableLength && state.finished === stream.writableFinished &&
      state.ending === stream.writableEnded && state.errored === stream.errored &&
      state.destroyed === stream.destroyed && state.closed === stream.closed, event);
    check(error == null || error === failure, 'original error');
    events.push(event);
    trace.push([event, state.length, state.needDrain, state.ending, state.ended, state.finished,
      state.errored === failure, state.errorEmitted, state.destroyed, state.closed, error === failure]);
  }
  for (const name of ['drain', 'prefinish', 'finish', 'error', 'close'])
    stream.on(name, error => record(name, error));
  return {state, record, events};
}

for (const mode of ['drain', 'end', 'fail']) {
  let complete;
  const stream = new Writable({highWaterMark: 3, write(chunk, encoding, done) { complete = done; }});
  const {state, record, events} = watch(stream);
  check(stream.write('\u00e9', error => record('first', error)), 'below watermark');
  check(!stream.write('a', error => record('second', error)), 'at watermark');
  check(state.length === 3 && state.needDrain, 'active and queued bytes');
  record(mode);
  complete();
  check(state.length === 1 && state.needDrain, 'pending drain');
  if (mode === 'drain') complete();
  stream.end(error => record('end callback', error));
  check(state.ended && !state.finished && !stream.writableNeedDrain &&
    state.needDrain === (mode !== 'drain'), 'end before finish');
  if (mode !== 'drain') complete(mode === 'fail' ? failure : undefined);
  await turn();
  const expected = mode === 'fail' ? 'second,end callback,error,close' :
    (mode === 'drain' ? 'drain,' : '') + 'second,prefinish,end callback,finish,close';
  check(events.join() === mode + ',first,' + expected, events.join());
  check(state.errorEmitted === (mode === 'fail') && state.closed, 'closed');
}

let release;
const pending = new Writable({highWaterMark: 1, write(chunk, encoding, done) { release = done; }});
const finalWrite = watch(pending);
pending.end('x', error => finalWrite.record('end callback', error));
check(finalWrite.state.needDrain && !pending.writableNeedDrain, 'end chunk at watermark');
finalWrite.record('end chunk');
release();
await turn();
check(finalWrite.events.join() === 'end chunk,prefinish,end callback,finish,close', 'no drain after end');

const failed = new Writable({write(chunk, encoding, done) { done(failure); }});
const syncError = watch(failed);
check(!failed.write('x', error => syncError.record('write callback', error)), 'sync failure');
check(syncError.state.errored === failure && !syncError.state.errorEmitted, 'deferred error');
failed.end(error => syncError.record('end callback', error));
await turn();
check(syncError.events.join() === 'write callback,end callback,error,close', 'sync error order');

class Sink extends Writable {
  _write(chunk, encoding, done) { done(); }
}
const sink = new Sink();
const {state, record, events} = watch(sink);
sink.write('a', error => record('write callback', error));
sink.end(error => record('end callback', error));
check(state.ended && !state.finished, 'deferred finish');
await turn();
check(events.join() === 'prefinish,write callback,end callback,finish,close', events.join());

const duplex = new Duplex({readableObjectMode: true, read() { this.push(null); }});
const read = duplex._readableState;
const write = watch(duplex);
check(read.objectMode && !read.endEmitted, 'readable start');
duplex.on('end', () => {
  check(read.endEmitted, 'readable end');
  duplex.end();
});
duplex.resume();
await turn();
check(write.state.finished && write.state.closed, 'duplex close');
console.log(JSON.stringify(trace));
