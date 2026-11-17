import EventEmitter from 'node:events';
function check(v) { if (!v) throw new Error('EventEmitter construction'); }
class Derived extends EventEmitter {}
function Classic() { EventEmitter.call(this); }
Object.setPrototypeOf(Classic.prototype, EventEmitter.prototype);
for (const e of [new Derived(), new Classic()]) {
  check(e instanceof EventEmitter && Object.prototype.toString.call(e) === '[object Object]');
  let calls = 0;
  e.on('event', function() { check(this === e);++calls; });e.emit('event');check(calls === 1);
}
const plain = {};
EventEmitter.call(plain);
let calls = 0;
EventEmitter.prototype.on.call(plain, 'event', function() { check(this === plain);++calls; });
EventEmitter.prototype.emit.call(plain, 'event');check(calls === 1);
const target = new EventEmitter();
target.on('event', function() { check(this === proxy);++calls; });
const proxy = new Proxy(target, {});
proxy.emit('event');check(calls === 2 && proxy.listenerCount('event') === 1);
