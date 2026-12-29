(function(make, get, reserve, retire, warning, isError, error, defaultLimit) {
  'use strict';
  const holderKey = Symbol('EventEmitter state');
  const apply = Reflect.apply;
  const define = Object.defineProperty;
  const string = String;
  const create = Object.create, ownKeys = Reflect.ownKeys, isNaN = Number.isNaN;
  const slice = Array.prototype.slice, push = Array.prototype.push;
  const unshift = Array.prototype.unshift, splice = Array.prototype.splice;
  const map = Array.prototype.map, filter = Array.prototype.filter;
  function state(self) {
    const native = get(self);
    if (native !== undefined) return [self, native];
    let holder = self[holderKey];
    if (!holder) {
      holder = make({events: create(null)});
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
  function maximum(value) {
    if (typeof value !== 'number') throw error(1,'ERR_INVALID_ARG_TYPE','The maximum must be a number');
    if (value < 0 || isNaN(value)) throw error(2,'ERR_OUT_OF_RANGE','The maximum is out of range');
    return value;
  }
  function EventEmitter(options) {
    const capture = options == null ? undefined : options.captureRejections;
    if (capture !== undefined) {
      if (typeof capture !== 'boolean') throw error(1,'ERR_INVALID_ARG_TYPE','captureRejections must be boolean');
      if (capture) throw error(0,'ERR_QAPLET_UNSUPPORTED','captureRejections is not supported');
    }
    if (new.target) {
      const object = make({events:create(null)}, this);
      // A nonconfigurable self link makes ordinary Proxy receivers share the
      // same state without a Runtime-rooted map or an interchangeable token.
      define(object, holderKey, {value:object});
      return object;
    }
    state(this);
  }
  EventEmitter.EventEmitter = EventEmitter;
  define(EventEmitter,'defaultMaxListeners',{enumerable:true,configurable:true,
    get() { return defaultLimit(); },set(value) { defaultLimit(value); }});
  EventEmitter.prototype.setMaxListeners = function(value) { state(this)[1].maximum = maximum(value);return this; };
  EventEmitter.prototype.getMaxListeners = function() { const value = state(this)[1].maximum;return value === undefined ? defaultLimit() : value; };
  // Public slots are functions. A private subscriber keeps an opaque slot
  // so that removing and re-adding the same function transfers no ownership.
  function callbackOf(slot) { return typeof slot === 'function' ? slot : slot?.callback; }
  function add(self, event, listener, prepend, once, owns) {
    invalidListener(listener);
    event = key(event);
    const pair = state(self), holder = pair[0], data = pair[1];
    const original = listener;
    let slot;
    if (once) {
      let fired = false;
      listener = function(...args) {
        if (fired || (owns && slot.settled)) return;
        if (owns) {
          fired = true;
          remove(self, event, listener, slot);
          // removeListener can synchronously cancel the pending operation.
          if (slot.settled) return;
          slot.settled = true;
        } else {
          self.removeListener(event, listener);
          fired = true;
        }
        return apply(original, self, args);
      };
      listener.listener = original;
    }
    if (data.events.newListener) self.emit('newListener', event, listener.listener || listener);
    // newListener may have transferred the transport to another owner.
    // A retired subscriber must neither reserve quota nor publish a callback.
    if (owns && !owns()) return false;
    slot = owns ? {callback:listener, original, settled:false} : listener;
    reserve(holder);
    let rollback;
    try {
      // An internal consumer may need a second managed subscription. Admit it
      // while the public reservation is held and before publishing the listener.
      rollback = data.listenerAdmission?.(event);
      const existing = data.events[event];
      // Node stores a lone listener separately. Growing it creates a new array,
      // leaving an in-progress remove-all traversal on its original records.
      const listeners = existing && existing.length === 1 ? apply(slice,existing,[]) : existing || [];
      let warned = false;
      const max = data.maximum === undefined ? defaultLimit() : data.maximum;
      if (max > 0 && listeners.length + 1 > max && !listeners.warned) {
        const notification = error(0, undefined, 'Possible EventEmitter memory leak detected');
        const names = ['name','emitter','type','count'];
        const values = ['MaxListenersExceededWarning',self,event,listeners.length+1];
        for (let i=0;i<names.length;++i)
          define(notification, names[i], {value:values[i], configurable:true, writable:true, enumerable:true});
        warning(notification, 'MaxListenersExceededWarning', 'Possible EventEmitter memory leak detected');
        warned = true;
      }
      if (prepend) apply(unshift,listeners,[slot]);else apply(push,listeners,[slot]);
      if (warned) listeners.warned = true;
      data.events[event] = listeners;
    } catch (error) {
      try { rollback?.(); } catch {}
      retire(holder);
      throw error;
    }
    return owns ? slot : self;
  }
  EventEmitter.prototype.on = function(event, listener) { return add(this,event,listener,false,false); };
  EventEmitter.prototype.once = function(event, listener) { return add(this,event,listener,false,true); };
  EventEmitter.prototype.prependListener = function(event, listener) { return add(this,event,listener,true,false); };
  EventEmitter.prototype.prependOnceListener = function(event, listener) { return add(this,event,listener,true,true); };
  EventEmitter.prototype.emit = function(event, ...args) {
    const data = state(this)[1];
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
    if (listeners.length === 1) {
      apply(callbackOf(listeners[0]), this, args);
      return true;
    }
    const snapshot = apply(slice,listeners,[]);
    for (let i=0;i<snapshot.length;++i) apply(callbackOf(snapshot[i]), this, args);
    return true;
  };
  EventEmitter.prototype.addListener = EventEmitter.prototype.on;
  // Only public removal matches wrappers by .listener. Private teardown
  // does not read any properties of unrelated application callbacks.
  function remove(self, event, listener, ownedSlot) {
    invalidListener(listener);
    const pair = state(self), holder = pair[0], data = pair[1];
    event = key(event);
    const listeners = data.events[event];
    if (!listeners) return self;
    for (let i = listeners.length - 1; i >= 0; --i) {
      const slot = listeners[i];
      const removed = callbackOf(slot);
      if (ownedSlot ? slot === ownedSlot : removed === listener || removed.listener === listener) {
        // Node unwraps its singleton representation, but array removal reports
        // the requested callback (which may be the actual once wrapper).
        let notification = listener;
        if (listeners.length === 1)
          notification = ownedSlot ? ownedSlot.original : removed.listener || removed;
        // Keep the final record in the detached array: remove-all may still be
        // traversing it while a notification removes this last registration.
        if (listeners.length === 1) delete data.events[event];
        else {
          apply(splice,listeners,[i,1]);
          if (listeners.length === 1) delete listeners.warned;
        }
        retire(holder);
        if (data.events.removeListener) self.emit('removeListener', event, notification);
        break;
      }
    }
    return self;
  }
  EventEmitter.prototype.removeListener = function(event, listener) {
    return remove(this, event, listener);
  };
  EventEmitter.prototype.off = EventEmitter.prototype.removeListener;
  EventEmitter.prototype.removeAllListeners = function(event) {
    const pair = state(this), holder = pair[0], data = pair[1];
    if (data.events.removeListener) {
      if (!arguments.length) {
        const names = ownKeys(data.events);
        for (let i=0;i<names.length;++i) if (names[i] !== 'removeListener') this.removeAllListeners(names[i]);
        this.removeAllListeners('removeListener');
        // Node discards registrations added reentrantly during remove-all.
        const remaining = ownKeys(data.events);
        for (let index=0;index<remaining.length;++index) {
          const name = remaining[index];
          for (let i = 0; i < data.events[name].length; ++i) retire(holder);
          delete data.events[name];
        }
      } else {
        event = key(event);
        const listeners = data.events[event];
        if (listeners) for (let i = listeners.length - 1; i >= 0; --i) this.removeListener(event, callbackOf(listeners[i]));
      }
      return this;
    }
    const names = arguments.length ? [key(event)] : ownKeys(data.events);
    for (let index=0;index<names.length;++index) {
      const name = names[index];
      const listeners = data.events[name];
      if (!listeners) continue;
      for (let i = 0; i < listeners.length; ++i) retire(holder);
      delete data.events[name];
    }
    return this;
  };
  EventEmitter.prototype.rawListeners = function(event) {
    const data = state(this)[1];
    return apply(map,data.events[key(event)] || [],[callbackOf]);
  };
  EventEmitter.prototype.listeners = function(event) {
    return apply(map,state(this)[1].events[key(event)] || [],[slot => {
      const listener = callbackOf(slot);
      return listener.listener || listener;
    }]);
  };
  EventEmitter.prototype.listenerCount = function(event, listener) {
    const listeners = state(this)[1].events[key(event)] || [];
    if (typeof listener !== 'function') return listeners.length;
    return apply(filter,listeners,[slot => {
      const value = callbackOf(slot);
      return value === listener || value.listener === listener;
    }]).length;
  };
  EventEmitter.prototype.eventNames = function() { return ownKeys(state(this)[1].events); };
  const ownedListeners = {
    add(self, event, listener, owns, once = false) {
      return add(self, event, listener, false, once, owns);
    },
    remove(self, event, slot) {
      if (slot) remove(self, event, slot.original, slot);
    }
  };
  return {EventEmitter, ownedListeners, listenerAdmission(self, prepare) {
    state(self)[1].listenerAdmission = prepare;
  }};
})
