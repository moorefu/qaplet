'use strict';
const original = {
  create:Object.create, define:Object.defineProperty, nan:Number.isNaN,
  apply:Reflect.apply, keys:Reflect.ownKeys, slice:Array.prototype.slice,
  push:Array.prototype.push, unshift:Array.prototype.unshift,
  splice:Array.prototype.splice, map:Array.prototype.map, filter:Array.prototype.filter,
  iterator:Array.prototype[Symbol.iterator], Symbol, String
};
function poisoned() { throw new Error('mutable intrinsic was consulted'); }
let Events, emitter, calls = 0, removed;
try {
  Object.create = Object.defineProperty = Number.isNaN = Reflect.apply = Reflect.ownKeys = poisoned;
  Array.prototype.slice = Array.prototype.push = Array.prototype.unshift = poisoned;
  Array.prototype.splice = Array.prototype.map = Array.prototype.filter = poisoned;
  Array.prototype[Symbol.iterator] = poisoned;
  globalThis.Symbol = globalThis.String = poisoned;
  Events = require('node:events');
  emitter = new Events();
  function listener(value) { if (this !== emitter || value !== 7) throw new Error('listener'); ++calls; }
  emitter.on('event', listener).prependOnceListener('event', listener);
  emitter.emit('event', 7);
  if (emitter.listeners('event').length !== 1 || emitter.rawListeners('event').length !== 1 ||
      emitter.listenerCount('event', listener) !== 1 || emitter.eventNames()[0] !== 'event') throw new Error('queries');
  emitter.on('removeListener', function() { ++calls; });
  emitter.removeAllListeners();
  removed = emitter.listenerCount('event');
  emitter.setMaxListeners(0);
} finally {
  Object.create=original.create;Object.defineProperty=original.define;Number.isNaN=original.nan;
  Reflect.apply=original.apply;Reflect.ownKeys=original.keys;
  Array.prototype.slice=original.slice;Array.prototype.push=original.push;Array.prototype.unshift=original.unshift;
  Array.prototype.splice=original.splice;Array.prototype.map=original.map;Array.prototype.filter=original.filter;
  Array.prototype[original.Symbol.iterator]=original.iterator;
  globalThis.Symbol=original.Symbol;globalThis.String=original.String;
}
if (calls !== 3 || removed !== 0) throw new Error('dispatch and retirement');
import('node:events').then(namespace => {
  if (namespace.default !== Events || namespace.EventEmitter !== Events || Events.EventEmitter !== Events)
    throw new Error('CJS first builtin identity');
});
