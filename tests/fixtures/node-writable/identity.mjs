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
check(stream.pipeline === undefined && stream.prototype.pipe === undefined,
  'deferred exports and methods stay absent');
writeSync(1, '22-stream-identity\n');
