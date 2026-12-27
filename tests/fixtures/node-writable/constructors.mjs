/* SPDX-License-Identifier: MIT */
import {Writable, Readable, Duplex, Transform, PassThrough, Stream, finished} from 'node:stream';
import {EventEmitter} from 'node:events';

const check = (ok, label) => { if (!ok) throw new Error(label); };
const closed = s => new Promise(resolve => s.once('close', resolve));
const tick = () => new Promise(resolve => setImmediate(resolve));

function derive(Base) {
  function Child(options) {
    EventEmitter.call(this);
    this.on('probe', () => { this.identity = this; });
    check(Base.call(this, options) === undefined, Base.name + ' call result');
  }
  Child.prototype = Object.create(Base.prototype, {constructor: {value: Child}});
  return Child;
}

for (const Base of [Writable, Readable, Duplex, Transform, PassThrough]) {
  const Child = derive(Base);
  class Subclass extends Base {}
  const s = new Child({highWaterMark: 7});
  check(s instanceof Child && s instanceof Base && s instanceof Stream &&
    s instanceof EventEmitter, Base.name + ' inherited prototype');
  s.emit('probe');
  check(s.identity === s, 'preexisting listeners');
  if (s instanceof Readable) check(s.readableHighWaterMark === 7, 'read options');
  if (Base !== Readable) check(s instanceof Writable && s.writableHighWaterMark === 7, 'write options');
  const foreign = {};
  const instances = [s, new Subclass(), Base(), Base.call(foreign)];
  check(instances[1] instanceof Subclass && !(s instanceof Subclass), 'class inheritance');
  check(!(foreign instanceof Base) && !Object.hasOwn(foreign, '_events'), 'foreign receiver');
  for (const instance of instances) {
    check(instance instanceof Base, 'factory ' + Base.name);
    const done = closed(instance);
    instance.destroy();
    await done;
    check(instance.destroyed && instance.closed, 'close ' + Base.name);
  }
  let rejected;
  try { Base.call(Object.freeze(Object.create(Base.prototype))); }
  catch (error) { rejected = error; }
  check(rejected instanceof TypeError, 'frozen ' + Base.name);
}
const Writer = derive(Writable);
const events = [];
let release;
const writer = new Writer({
  highWaterMark: 1,
  write(chunk, encoding, done) { check(this === writer, 'write receiver'); release = done; }
});
for (const event of ['drain', 'finish', 'close']) writer.on(event, () => events.push(event));
check(!writer.write('a') && writer.writableNeedDrain, 'backpressure');
release();
await tick();
check(!writer.writableNeedDrain && events.join() === 'drain', 'drain');
const done = closed(writer);
writer.end();
await done;
check(events.join() === 'drain,finish,close', 'lifecycle');
const failure = new Error('failure');
const bad = new Writer({write(chunk, enc, cb) { cb(failure); }});
const failed = closed(bad);
const errors = [];
bad.on('error', error => errors.push(error));
bad.write('x', error => errors.push(error));
await failed;
check(errors.length === 2 && errors.every(error => error === failure), 'error identity');

const Filter = derive(Transform);
const filter = new Filter({transform(chunk, encoding, cb) { cb(null, chunk); }});
const chunks = [];
filter.on('data', chunk => chunks.push(chunk.toString()));
const flushed = closed(filter);
filter.end('text');
await flushed;
check(chunks.join() === 'text', 'transform flush');

const duplex = new (derive(PassThrough))({emitClose: false});
let calls = 0;
finished(duplex, error => { check(!error, 'pass through'); ++calls; });
duplex.resume();
duplex.end('hello');
await tick();
await tick();
check(calls === 1 && duplex.closed, 'finished once');
console.log('stream constructors ok');
