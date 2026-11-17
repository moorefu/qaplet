(function(make, get, reserve, retire, warning, isError, error) {
  'use strict';
  const holderKey = Symbol('EventEmitter state');
  const apply = Reflect.apply;
  const define = Object.defineProperty;
  const string = String;
  function state(self) {
    const native = get(self);
    if (native !== undefined) return [self, native];
    let holder = self[holderKey];
    if (!holder) {
      holder = make({events: Object.create(null)});
      define(self, holderKey, {value:holder});
    }
    return [holder, get(holder)];
  }
  function key(value) { return typeof value === 'symbol' || typeof value === 'string' ? value : string(value); }
  function invalidListener(value) {
    if (typeof value !== 'function') {
      throw error(1, 'ERR_INVALID_ARG_TYPE', 'The listener argument must be a function');
    }
  }
  let defaultMax = 10;
  function maximum(value) {
    if (typeof value !== 'number') throw error(1,'ERR_INVALID_ARG_TYPE','The maximum must be a number');
    if (value < 0 || Number.isNaN(value)) throw error(2,'ERR_OUT_OF_RANGE','The maximum is out of range');
    return value;
  }
  function EventEmitter(options) {
    const capture = options == null ? undefined : options.captureRejections;
    if (capture !== undefined) {
      if (typeof capture !== 'boolean') throw error(1,'ERR_INVALID_ARG_TYPE','captureRejections must be boolean');
      if (capture) throw error(0,'ERR_QAPLET_UNSUPPORTED','captureRejections is not supported');
    }
    if (new.target) {
      const object = make({events:Object.create(null)}, this);
      // A nonconfigurable self link makes ordinary Proxy receivers share the
      // same state without a Runtime-rooted map or an interchangeable token.
      define(object, holderKey, {value:object});
      return object;
    }
    state(this);
  }
  EventEmitter.EventEmitter = EventEmitter;
  define(EventEmitter,'defaultMaxListeners',{enumerable:true,configurable:true,
    get() { return defaultMax; },set(value) { defaultMax = maximum(value); }});
  EventEmitter.prototype.setMaxListeners = function(value) { state(this)[1].maximum = maximum(value);return this; };
  EventEmitter.prototype.getMaxListeners = function() { const value = state(this)[1].maximum;return value === undefined ? defaultMax : value; };
  function add(self, event, listener, prepend, once) {
    invalidListener(listener);
    event = key(event);
    const [holder, data] = state(self);
    if (once) {
      const original = listener;
      let fired = false;
      listener = function(...args) {
        if (fired) return;
        self.removeListener(event, listener);
        fired = true;
        return apply(original, self, args);
      };
      listener.listener = original;
    }
    if (data.events.newListener) self.emit('newListener', event, listener.listener || listener);
    reserve(holder);
    try {
      const existing = data.events[event];
      // Node stores a lone listener separately. Growing it creates a new array,
      // leaving an in-progress remove-all traversal on its original records.
      const listeners = existing && existing.length === 1 ? existing.slice() : existing || [];
      let warned = false;
      const max = data.maximum === undefined ? defaultMax : data.maximum;
      if (max > 0 && listeners.length + 1 > max && !listeners.warned) {
        const notification = error(0, undefined, 'Possible EventEmitter memory leak detected');
        for (const [name, value] of [['name','MaxListenersExceededWarning'], ['emitter',self], ['type',event], ['count',listeners.length + 1]]) {
          define(notification, name, {value, configurable:true, writable:true, enumerable:true});
        }
        warning(notification, 'MaxListenersExceededWarning', 'Possible EventEmitter memory leak detected');
        warned = true;
      }
      if (prepend) listeners.unshift(listener);else listeners.push(listener);
      if (warned) listeners.warned = true;
      data.events[event] = listeners;
    } catch (error) { retire(holder); throw error; }
    return self;
  }
  EventEmitter.prototype.on = function(event, listener) { return add(this,event,listener,false,false); };
  EventEmitter.prototype.once = function(event, listener) { return add(this,event,listener,false,true); };
  EventEmitter.prototype.prependListener = function(event, listener) { return add(this,event,listener,true,false); };
  EventEmitter.prototype.prependOnceListener = function(event, listener) { return add(this,event,listener,true,true); };
  EventEmitter.prototype.emit = function(event, ...args) {
    const [, data] = state(this);
    event = key(event);
    const listeners = data.events[event];
    if (!listeners || !listeners.length) {
      if (event === 'error') {
        if (isError(args[0])) throw args[0];
        const unhandled = error(0, 'ERR_UNHANDLED_ERROR', 'Unhandled error event');
        define(unhandled, 'context', {value:args[0], configurable:true, writable:true, enumerable:true});
        throw unhandled;
      }
      return false;
    }
    for (const listener of listeners.slice()) apply(listener, this, args);
    return true;
  };
  EventEmitter.prototype.addListener = EventEmitter.prototype.on;
  EventEmitter.prototype.removeListener = function(event, listener) {
    invalidListener(listener);
    const [holder, data] = state(this);
    event = key(event);
    const listeners = data.events[event];
    if (!listeners) return this;
    for (let i = listeners.length - 1; i >= 0; --i) {
      if (listeners[i] === listener || listeners[i].listener === listener) {
        const removed = listeners[i];
        // Node unwraps its singleton representation, but array removal reports
        // the requested callback (which may be the actual once wrapper).
        const notification = listeners.length === 1 ? removed.listener || removed : listener;
        // Keep the final record in the detached array: remove-all may still be
        // traversing it while a notification removes this last registration.
        if (listeners.length === 1) delete data.events[event];
        else {
          listeners.splice(i, 1);
          if (listeners.length === 1) delete listeners.warned;
        }
        retire(holder);
        if (data.events.removeListener) this.emit('removeListener', event, notification);
        break;
      }
    }
    return this;
  };
  EventEmitter.prototype.off = EventEmitter.prototype.removeListener;
  EventEmitter.prototype.removeAllListeners = function(event) {
    const [holder, data] = state(this);
    if (data.events.removeListener) {
      if (!arguments.length) {
        for (const name of Reflect.ownKeys(data.events)) if (name !== 'removeListener') this.removeAllListeners(name);
        this.removeAllListeners('removeListener');
        // Node discards registrations added reentrantly during remove-all.
        for (const name of Reflect.ownKeys(data.events)) {
          for (let i = 0; i < data.events[name].length; ++i) retire(holder);
          delete data.events[name];
        }
      } else {
        event = key(event);
        const listeners = data.events[event];
        if (listeners) for (let i = listeners.length - 1; i >= 0; --i) this.removeListener(event, listeners[i]);
      }
      return this;
    }
    const names = arguments.length ? [key(event)] : Reflect.ownKeys(data.events);
    for (const name of names) {
      const listeners = data.events[name];
      if (!listeners) continue;
      for (let i = 0; i < listeners.length; ++i) retire(holder);
      delete data.events[name];
    }
    return this;
  };
  EventEmitter.prototype.rawListeners = function(event) {
    const [, data] = state(this);
    return (data.events[key(event)] || []).slice();
  };
  EventEmitter.prototype.listeners = function(event) {
    return (state(this)[1].events[key(event)] || []).map(listener => listener.listener || listener);
  };
  EventEmitter.prototype.listenerCount = function(event, listener) {
    const listeners = state(this)[1].events[key(event)] || [];
    return typeof listener === 'function' ? listeners.filter(value => value === listener || value.listener === listener).length : listeners.length;
  };
  EventEmitter.prototype.eventNames = function() { return Reflect.ownKeys(state(this)[1].events); };
  return EventEmitter;
})
