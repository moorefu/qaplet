(function(make, get, reserve, retire, warning) {
  'use strict';
  const states = new WeakMap();
  const apply = Reflect.apply;
  const define = Object.defineProperty;
  function state(self) {
    let holder = states.get(self);
    if (!holder) {
      holder = make({events: Object.create(null)});
      states.set(self, holder);
    }
    return [holder, get(holder)];
  }
  function key(value) { return typeof value === 'symbol' ? value : String(value); }
  function invalidListener(value) {
    if (typeof value !== 'function') {
      const error = new TypeError('The listener argument must be a function');
      define(error, 'code', {value:'ERR_INVALID_ARG_TYPE', configurable:true, writable:true, enumerable:true});
      throw error;
    }
  }
  function EventEmitter() { state(this); }
  EventEmitter.EventEmitter = EventEmitter;
  EventEmitter.prototype.on = function(event, listener) {
    invalidListener(listener);
    event = key(event);
    const [holder, data] = state(this);
    reserve(holder);
    try {
      const listeners = data.events[event] || [];
      let warned = false;
      if (listeners.length + 1 > 10 && !listeners.warned) {
        const error = new Error('Possible EventEmitter memory leak detected');
        for (const [name, value] of [['name','MaxListenersExceededWarning'], ['emitter',this], ['type',event], ['count',listeners.length + 1]]) {
          define(error, name, {value, configurable:true, writable:true, enumerable:true});
        }
        warning(error, 'MaxListenersExceededWarning', 'Possible EventEmitter memory leak detected');
        warned = true;
      }
      listeners.push(listener);
      if (warned) listeners.warned = true;
      data.events[event] = listeners;
    } catch (error) { retire(holder); throw error; }
    return this;
  };
  EventEmitter.prototype.emit = function(event, ...args) {
    const [, data] = state(this);
    const listeners = data.events[key(event)];
    if (!listeners || !listeners.length) return false;
    for (const listener of listeners.slice()) apply(listener, this, args);
    return true;
  };
  return EventEmitter;
})
