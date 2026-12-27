/* SPDX-License-Identifier: MIT */
import stream, {Duplex, PassThrough, Readable, Stream, Transform, Writable} from 'node:stream';
import alias from 'stream';
import EventEmitter from 'node:events';
import {writeSync} from 'node:fs';
import {createRequire, isBuiltin, builtinModules} from 'node:module';
const require = createRequire(import.meta.url);
const check = (condition, property) => { if (!condition) throw Error(property); };
check(stream === Stream && stream === alias && stream.Stream === Stream, 'Stream default identity');
check(require('stream') === stream && require('node:stream') === stream, 'CommonJS identity');
check(require('node:stream').Writable === Writable, 'Writable identity');
check(new Writable() instanceof Stream && new Stream() instanceof EventEmitter, 'EventEmitter inheritance');
check(isBuiltin('stream') && isBuiltin('node:stream') && builtinModules.includes('stream'), 'registration');
check(stream.Duplex === Duplex && stream.Transform === Transform && stream.PassThrough === PassThrough &&
  stream.Readable === Readable, 'composed Stream export identity');
check(typeof stream.prototype.pipe === 'function', 'legacy pipe');
function pipeCase(terminal, end = true) {
  const source = Object.create(Stream.prototype);
  const sink = new EventEmitter();
  const events = [];
  source.readable = sink.writable = true;
  source.pause = () => events.push('pause');
  source.resume = () => events.push('resume');
  sink.once('pipe', input => check(input === source, 'pipe source'));
  sink.write = item => { events.push(item); return false; };
  sink.end = () => events.push('end');
  sink.destroy = () => events.push('destroy');
  check(source.pipe(sink, {end}) === sink, 'legacy return');
  source.emit('data', 'first');
  sink.emit('drain');
  let expected = 'first,pause,resume';
  if (terminal === 'error' || terminal === 'sink-error') {
    const error = new Error('unhandled');
    let caught;
    try { (terminal === 'error' ? source : sink).emit('error', error); }
    catch (reason) { caught = reason; }
    check(caught === error, 'error identity');
  } else if (terminal === 'sink-close') sink.emit('close');
  else {
    source.emit(terminal);
    if (end) expected += terminal === 'end' ? ',end' : ',destroy';
  }
  source.emit('end');
  source.emit('close');
  source.emit('data', 'late');
  sink.emit('drain');
  check(events.join() === expected, 'legacy terminal ' + terminal);
  check(!source.eventNames().length && !sink.eventNames().length, 'pipe listener leak');
}
for (const terminal of ['end', 'close', 'sink-close', 'error', 'sink-error']) pipeCase(terminal);
pipeCase('end', false);
pipeCase('close', false);
const sinkOnly = new Writable();
const pipeError = new Promise(resolve => sinkOnly.once('error', resolve));
check(sinkOnly.pipe(new Stream()) === undefined, 'writable-only return');
check((await pipeError).code === 'ERR_STREAM_CANNOT_PIPE', 'writable-only pipe');
let replaced = 0;
// Legacy constructors may initialize a fresh receiver, never replace an
// owned queue. Unlike Node's reinitialization, pending state must survive.
for (const Base of [Writable, Readable, Duplex, Transform, PassThrough]) {
  const receiver = Object.create(Base.prototype);
  const options = {highWaterMark: 3};
  check(Base.call(receiver, options) === undefined, 'initialize ' + Base.name);
  const state = receiver._writableState ?? receiver._readableState;
  let error;
  try { Base.call(receiver, {highWaterMark: 7}); } catch (cause) { error = cause; }
  const current = receiver._writableState ?? receiver._readableState;
  const high = receiver.writableHighWaterMark ?? receiver.readableHighWaterMark;
  if (!error) {
    check(current !== state && high === 7, 'replacement state');
    replaced++;
  } else {
    check(error.code === 'ERR_QAPLET_UNSUPPORTED', 'repeat ' + Base.name);
    check(current === state && high === 3, 'original state');
  }
  receiver.destroy();
}
check(replaced === 0 || replaced === 5, 'mixed receiver policy');
if (!replaced) {
  let release, completed = 0, finished = 0, rejected;
  const writer = new Writable({write(chunk, encoding, done) { release = done; }});
  writer.on('finish', () => ++finished);
  writer.write('x', () => ++completed);
  try { Writable.call(writer); } catch (error) { rejected = error; }
  check(rejected?.code === 'ERR_QAPLET_UNSUPPORTED' && writer.writableLength === 1, 'pending queue');
  const closed = new Promise(resolve => writer.once('close', resolve));
  writer.end();
  release();
  await closed;
  check(completed === 1 && finished === 1 && !writer.writableLength, 'pending ownership');
}
// Unlike Node, Qaplet must not deliver after a synchronous close or leave a
// partially registered pipe attached to a terminal receiver.
if (!replaced) for (const hook of ['writable', 'write', 'source-error', 'sink-error', 'source-end']) {
  const source = Object.create(Stream.prototype);
  const sink = new EventEmitter();
  let writes = 0, ends = 0, pipes = 0;
  sink.writable = true;
  sink.write = () => { ++writes; return false; };
  sink.end = () => ++ends;
  const old = () => ++pipes;
  sink.on('pipe', old);
  const getter = hook === 'writable' || hook === 'write';
  if (getter) {
    const value = sink[hook];
    Object.defineProperty(sink, hook, {get() { sink.emit('close'); return value; }});
  } else {
    const emitter = hook === 'source-error' ? source : sink;
    const duringSetup = event => {
      if (event === 'error') {
        if (hook === 'source-end') source.emit('end');
        else sink.emit('close');
      }
    };
    emitter.on('newListener', duringSetup);
    source.pipe(sink);
    emitter.removeListener('newListener', duringSetup);
  }
  if (getter) source.pipe(sink);
  source.emit('data', 'late');
  check(!writes && ends === Number(hook === 'source-end') && pipes === Number(getter), 'terminal ' + hook);
  check(sink.listeners('pipe')[0] === old, 'preexisting listener');
  sink.removeListener('pipe', old);
  check(!source.eventNames().length && !sink.eventNames().length, 'terminal listeners ' + hook);
}
for (const side of ['readable', 'resume']) {
  const source = Object.create(Stream.prototype);
  const sink = new EventEmitter();
  const failure = Error(side);
  const fail = () => { throw failure; };
  source.readable = sink.writable = true;
  source.resume = fail;
  if (side === 'readable') Object.defineProperty(source, 'readable', {get: fail});
  sink.write = () => true;
  sink.end = () => {};
  source.pipe(sink);
  let caught;
  try { sink.emit('drain'); } catch (error) { caught = error; }
  check(caught === failure, 'drain error identity ' + side);
  // The Node oracle leaves the pipe connected until explicitly closed.
  // Qaplet releases its listeners as soon as the callback fails.
  if (replaced) source.emit('close');
  check(!source.eventNames().length && !sink.eventNames().length, 'drain listener leak ' + side);
}
writeSync(1, replaced ? '22-stream-identity:reinitialized\n' : '22-stream-identity\n');
