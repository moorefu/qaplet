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
check(stream.prototype.pipe === undefined, 'legacy base pipe stays absent');
// Legacy constructors may initialize a fresh receiver, never replace an
// owned queue. Unlike Node's reinitialization, pending state must survive.
for (const Base of [Writable, Readable, Duplex, Transform, PassThrough]) {
  const receiver = Object.create(Base.prototype);
  const options = {highWaterMark: 3};
  check(Base.call(receiver, options) === undefined, 'initialize ' + Base.name);
  const state = receiver._writableState ?? receiver._readableState;
  let error;
  try { Base.call(receiver, {highWaterMark: 7}); } catch (cause) { error = cause; }
  check(error?.code === 'ERR_QAPLET_UNSUPPORTED', 'repeat ' + Base.name);
  check((receiver._writableState ?? receiver._readableState) === state &&
    (receiver.writableHighWaterMark ?? receiver.readableHighWaterMark) === 3, 'original state');
  receiver.destroy();
}
writeSync(1, '22-stream-identity\n');
