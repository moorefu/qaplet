/* SPDX-License-Identifier: MIT */
(function (bindings) {
  'use strict';

  const {lookup: submit, cancel, abort} = bindings;
  const {queueMicrotask: defer, setTimeout: schedule, clearTimeout: clear, performance} = globalThis;
  const now = performance.now.bind(performance);
  const {assign} = Object;
  const {isInteger} = Number;
  const {isArray} = Array;
  const ErrorType = Error, Type = TypeError, Range = RangeError, PromiseType = Promise;
  const invalid = message => assign(new Type(message), {code: 'ERR_INVALID_ARG_TYPE'});

  function failure(hostname, code, detail) {
    return assign(new ErrorType('getaddrinfo ' + code + ' ' + hostname), {
      code, hostname, syscall: 'getaddrinfo', errno: detail?.gai ?? code
    }, detail);
  }

  function request(hostname, options, callback) {
    if (typeof hostname !== 'string') throw invalid('Expected a hostname string');
    if (typeof options === 'number') options = {family: options};
    if (options == null) options = {__proto__: null};
    if (typeof options !== 'object' || isArray(options)) throw invalid('Invalid lookup options');
    const {family = 0, all = false, signal, timeout = 0} = options;
    const version = family === 'IPv4' ? 4 : family === 'IPv6' ? 6 : family;
    if (version !== 0 && version !== 4 && version !== 6)
      throw assign(new Type('Expected family 0, 4 or 6'), {code: 'ERR_INVALID_ARG_VALUE'});
    if (typeof all !== 'boolean') throw invalid('Expected a boolean for all');
    if (!isInteger(timeout) || timeout < 0 || timeout > 2147483647)
      throw assign(new Range('Invalid DNS timeout'), {code: 'ERR_OUT_OF_RANGE'});
    if (signal !== undefined && (signal === null || typeof signal !== 'object' ||
        typeof signal.aborted !== 'boolean' || typeof signal.addEventListener !== 'function' ||
        typeof signal.removeEventListener !== 'function')) throw invalid('Expected an AbortSignal');

    let id, timer, deadline, listening = false;
    // The worker can still be blocked in getaddrinfo after cancellation.
    // Detach the public continuation before cleanup or any reentrant JS.
    function release(stop) {
      const done = callback;
      callback = undefined;
      if (stop && id != null) cancel(id);
      if (timer !== undefined) clear(timer);
      if (listening) {
        listening = false;
        try { abort.remove(signal, onAbort); } catch { abort.rollback(signal, onAbort); }
      }
      return done;
    }
    function stop(error) {
      if (!callback) return;
      const done = release(true);
      defer(() => done(error));
    }
    function onAbort() {
      if (callback) stop(assign(new ErrorType('The operation was aborted', {cause: signal.reason}),
        {name: 'AbortError', code: 'ABORT_ERR'}));
    }
    function onTimeout() {
      stop(failure(hostname, 'ETIMEDOUT'));
    }
    function complete(error, addresses) {
      if (!callback) return;
      // A result handoff can run before an already due timer.
      if (timeout && now() >= deadline) return onTimeout();
      const done = release(false);
      if (error) return done(failure(hostname, error.code, error));
      if (!addresses?.length) return done(failure(hostname, 'ECANCELED'));
      done(null, all ? addresses : addresses[0], all);
    }

    if (signal?.aborted) return onAbort();
    try {
      if (signal) {
        listening = true;
        try { abort.listen(signal, onAbort, true); }
        catch (error) {
          // A signal override may have attached its listener before throwing.
          abort.rollback(signal, onAbort);
          throw error;
        }
        if (!callback) return;
        if (signal.aborted) return onAbort();
      }
      if (timeout) {
        deadline = now() + timeout;
        timer = schedule(onTimeout, timeout);
      }
      if (!callback) return;
      id = submit(hostname, version, complete);
      if (id === null) stop(failure(hostname, 'ENOTFOUND'));
    } catch (error) {
      if (callback) stop(error);
    }
  }

  function lookup(hostname, options, callback) {
    if (typeof options === 'function') {
      callback = options;
      options = undefined;
    }
    if (typeof callback !== 'function') throw invalid('Expected a lookup callback');
    request(hostname, options, (error, result, all) => {
      if (error) callback(error);
      else if (all) callback(null, result);
      else callback(null, result.address, result.family);
    });
  }

  const promises = {
    lookup(hostname, options) {
      return new PromiseType((resolve, reject) => {
        request(hostname, options, (error, result) => error ? reject(error) : resolve(result));
      });
    }
  };
  const dns = {lookup, promises};
  return {dns, promises};
})
