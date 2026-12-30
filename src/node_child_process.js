/* SPDX-License-Identifier: MIT */
(function (EventEmitter, makeStream, defer, start, windows, maximumArgs, abort, limits, buffer, setWindowIdentity) {
  'use strict';
  const apply = Reflect.apply;
  const then = Promise.prototype.then;
  const {emit, on, removeListener} = EventEmitter.prototype;
  const isArray = Array.isArray;
  const toString = String;
  const {join, pop, push} = Array.prototype;
  const {slice: sliceText, toUpperCase} = String.prototype;
  const {assign, defineProperties, hasOwn} = Object;
  const {min, floor} = Math;
  const isInteger = Number.isInteger;
  const {isEncoding, asBuffer, viewBytes} = buffer;
  const {byteLength, prototype: {toString: bufferText}} = Buffer;
  const {setTimeout: schedule, clearTimeout: unschedule} = globalThis;
  const ArrayBufferType = ArrayBuffer, Bytes = Uint8Array;
  const {resize, transferToFixedLength} = ArrayBufferType.prototype;
  const {set, subarray} = Bytes.prototype;
  const ErrorType = Error, Range = RangeError;
  const defaultSignal = windows ? 9 : 15;
  let connect, sendSignal, groupGrace, identify;

  // Reserve both fields before a grouped spawn. Publishing exit facts must
  // not extend a user-held child or invoke inherited setters during cleanup.
  function groupStatus(child) {
    const status = { __proto__: null };
    defineProperties(child, {
      qapletSignalNumber: { __proto__: null, enumerable: true, get: () => status.signal },
      qapletGroupCleanup: { __proto__: null, enumerable: true, get: () => status.cleanup }
    });
    return status;
  }

  class ChildProcess extends EventEmitter {
    #process;
    constructor() {
      super();
      this.pid = undefined;
      this.killed = false;
      this.exitCode = null;
      this.signalCode = null;
      this.stdin = this.stdout = this.stderr = null;
      this.stdio = [];
    }
    ref() { this.#process?.ref(); return this; }
    unref() { this.#process?.unref(); return this; }
    kill(signal = 'SIGTERM') {
      return sendSignal(this, signalNumber(signal));
    }

    static {
      groupGrace = (child, ms) => {
        if (!isInteger(ms) || ms <= 0 || ms > 2147483647)
          invalid('ERR_OUT_OF_RANGE', 'Expected a positive process group grace period');
        if (!child || typeof child !== 'object' || !(#process in child)) return false;
        const native = child.#process;
        if (!native || !hasOwn(native, 'groupGrace')) return false;
        return native.groupGrace(ms);
      };
      if (setWindowIdentity) identify = child => setWindowIdentity(child.#process);
      sendSignal = (child, number) => {
        if (!child.#process?.kill(number)) return false;
        child.killed = true;
        return true;
      };
      connect = (child, native, pipes, file, args, closed, execution, group) => {
        if (!native.startupError) child.#process = native;
        child.pid = native.pid;
        const endpoints = [native.stdin, native.stdout, native.stderr];
        const streams = [child.stdin, child.stdout, child.stderr];
        for (let i = 0; i < streams.length; ++i) {
          pipes[i]?.[1](endpoints[i]);
        }
        if (native.startupError) {
          const error = native.startupError;
          error.syscall = 'spawn ' + file;
          error.path = file;
          error.spawnargs = args;
          defer(() => {
            child.exitCode = error.errno;
            for (const stream of streams) stream?.destroy();
            try { apply(emit, child, ['error', error]); }
            finally { closed(); }
          });
          return;
        }
        defer(() => apply(emit, child, ['spawn']));
        apply(then, native.exited, [
          status => defer(() => {
            child.signalCode = status.signal === 15 ? 'SIGTERM' : status.signal === 9 ? 'SIGKILL' : null;
            if (group) {
              group.signal = windows ? null : status.signal || null;
              group.cleanup = status.groupCleanup;
            }
            child.exitCode = child.signalCode || (group && status.signal) ? null : status.exitCode;
            streams[0]?.destroy();
            execution?.exited();
            apply(emit, child, ['exit', child.exitCode, child.signalCode]);
            // After exit, discard unconsumed output so its pipes can reach EOF.
            for (let i = 1; i < streams.length; ++i) {
              const output = streams[i];
              if (output && !output.destroyed && output.readableFlowing === null) output.resume();
            }
          }),
          error => defer(() => {
            for (const stream of streams) stream?.destroy();
            apply(emit, child, ['error', error]);
          })
        ]);
        apply(then, native.closed, [() => defer(closed)]);
      };
    }
  }

  function signalNumber(signal) {
    if (signal === 'SIGTERM' || signal === 15) {
      if (windows) unsupported('SIGTERM');
      return 15;
    }
    if (signal === 'SIGKILL' || signal === 9) return 9;
    return unsupported('kill signal');
  }

  function invalid(code, message) {
    const error = new TypeError(message);
    error.code = code;
    throw error;
  }
  function unsupported(option) {
    const error = new Error('Unsupported child_process option: ' + option);
    error.code = 'ERR_QAPLET_UNSUPPORTED';
    throw error;
  }
  function route(value) {
    if (value == null || value === 'pipe') return 0;
    if (value === 'inherit') return 1;
    if (value === 'ignore') return 2;
    return unsupported('stdio');
  }
  function spawn(file, args, options) {
    return launch(file, args, options);
  }

  // Older runtimes silently ignore unknown options. Advertise support before spawn.
  Object.defineProperty(spawn, 'qapletProcessGroup', {value: true});
  Object.defineProperty(spawn, 'qapletGroupGrace', {value: groupGrace});

  function launch(file, args, options, prepare) {
    if (typeof file !== 'string') invalid('ERR_INVALID_ARG_TYPE', 'Spawn file must be a string');
    if (!file || file.includes('\0')) invalid('ERR_INVALID_ARG_VALUE', 'Invalid executable file');
    if (args != null && !isArray(args)) {
      if (typeof args !== 'object') invalid('ERR_INVALID_ARG_TYPE', 'Spawn arguments must be an array');
      options = args;
      args = null;
    }
    if (options != null && typeof options !== 'object') invalid('ERR_INVALID_ARG_TYPE', 'Spawn options must be an object');
    options ??= {__proto__: null};
    for (const key of ['detached', 'shell', 'windowsVerbatimArguments', 'windowsHide'])
      if (options[key] !== undefined && options[key] !== false) unsupported(key);
    for (const key of ['argv0', 'uid', 'gid', 'timeout', 'killSignal', 'signal'])
      if (options[key] !== undefined) unsupported(key);
    const group = hasOwn(options, 'qapletProcessGroup') ? options.qapletProcessGroup : undefined;
    if (group !== undefined && typeof group !== 'boolean')
      invalid('ERR_INVALID_ARG_TYPE', 'qapletProcessGroup must be a boolean');
    const cwd = options.cwd;
    if (cwd != null && typeof cwd !== 'string') invalid('ERR_INVALID_ARG_TYPE', 'Spawn cwd must be a string');
    if (cwd?.includes('\0')) invalid('ERR_INVALID_ARG_VALUE', 'Invalid spawn cwd');
    const modes = options.stdio;
    if (isArray(modes) && modes.length > 3) unsupported('stdio');
    const stdio = isArray(modes) ? [route(modes[0]), route(modes[1]), route(modes[2])] :
      [route(modes), route(modes), route(modes)];
    let env = options.env, environment;
    if (env != null) {
      if (typeof env !== 'object') invalid('ERR_INVALID_ARG_TYPE', 'Spawn env must be an object');
      environment = {__proto__: null};
      const names = [];
      for (const name in env) names[names.length] = name;
      if (windows) names.sort();
      const seen = {__proto__: null};
      for (const name of names) {
        const key = windows ? name.toUpperCase() : name;
        const value = env[name];
        if (seen[key] || value === undefined) continue;
        if (!name || name.includes('=') || name.includes('\0')) invalid('ERR_INVALID_ARG_VALUE', 'Invalid environment key');
        seen[key] = true;
        const text = toString(value);
        if (text.includes('\0')) invalid('ERR_INVALID_ARG_VALUE', 'Invalid environment value');
        environment[name] = text;
      }
    }
    const length = args?.length ?? 0;
    if (length > maximumArgs) {
      const error = new RangeError('Too many child arguments');
      error.code = 'ERR_QAPLET_LIMIT';
      throw error;
    }
    const argv = [file];
    const passed = [];
    for (let i = 0; i < length; ++i) {
      const value = toString(args[i]);
      if (value.includes('\0')) invalid('ERR_INVALID_ARG_VALUE', 'Invalid spawn argument');
      argv[i + 1] = passed[i] = value;
    }
    const child = new ChildProcess();
    const status = group === true ? groupStatus(child) : undefined;
    const pipes = [];
    let remaining = 1, execution;
    const closed = () => {
      if (--remaining !== 0) return;
      try { apply(emit, child, ['close', child.exitCode, child.signalCode]); }
      finally { execution?.dispose(); }
    };
    let native;
    try {
      for (let i = 0; i < 3; ++i) {
        if (stdio[i] !== 0) continue;
        pipes[i] = makeStream(i, null, false, closed, !!prepare);
        ++remaining;
      }
      child.stdin = pipes[0]?.[0] ?? null;
      child.stdout = pipes[1]?.[0] ?? null;
      child.stderr = pipes[2]?.[0] ?? null;
      child.stdio = [child.stdin, child.stdout, child.stderr];
      if (prepare) execution = prepare(child, passed);
      native = start(file, argv, cwd, environment, stdio, group === true);
    } catch (error) {
      try { execution?.dispose(); } catch { /* Keep the admission error. */ }
      for (let i = 0; i < pipes.length; ++i) pipes[i]?.[0].destroy();
      throw error;
    }
    connect(child, native, pipes, file, passed, closed, execution, status);
    execution?.activate();
    return child;
  }

  function captureOutput(stream, name, hardLimit, maximum, encoding, stop) {
    const capacity = min(limits[2], hardLimit, 2147483647);
    let storage = encoding ? undefined : new ArrayBufferType(0, {maxByteLength: capacity});
    let bytes = storage && new Bytes(storage);
    if (bytes) asBuffer(bytes); // Register this backing before growing it.
    const chunks = [];
    let length = 0, retained = 0;
    const data = chunk => {
      const text = typeof chunk === 'string';
      const size = value => text ? byteLength(value, stream.readableEncoding) : viewBytes(value);
      const count = size(chunk), available = maximum - length;
      const overflow = count > available;
      if (count > hardLimit - length && maximum > hardLimit) {
        stop(limitOutput(name));
        return;
      }
      if (overflow) {
        if (text) {
          // Node measures the chunk in bytes but slices encoded text in UTF-16 units.
          chunk = apply(sliceText, chunk, [0, available]);
          if (size(chunk) > hardLimit - length) {
            let lower = 0, upper = chunk.length;
            while (lower + 1 < upper) {
              const middle = floor((lower + upper) / 2);
              if (size(apply(sliceText, chunk, [0, middle])) <= hardLimit - length) lower = middle;
              else upper = middle;
            }
            chunk = apply(sliceText, chunk, [0, lower]);
          }
        } else {
          chunk = apply(subarray, chunk, [0, floor(available)]);
        }
      }
      if (text) {
        if (storage) {
          if (retained) apply(push, chunks, [apply(bufferText, asBuffer(bytes), [])]);
          storage = bytes = undefined;
        }
        apply(push, chunks, [chunk]);
      } else {
        const needed = retained + viewBytes(chunk);
        if (needed > capacity) { stop(limitOutput(name)); return; }
        try { if (needed !== retained) apply(resize, storage, [needed]); }
        catch (error) {
          if (error?.code !== 'ERR_QAPLET_LIMIT') throw error;
          stop(error);
          return;
        }
        apply(set, bytes, [chunk, retained]);
        retained = needed;
      }
      length += count;
      if (overflow) stop(assign(new Range(name + ' maxBuffer length exceeded'), {code: 'ERR_CHILD_PROCESS_STDIO_MAXBUFFER'}));
    };
    if (stream && encoding) stream.setEncoding(encoding);
    return {
      data,
      take() {
        if (!storage) return apply(join, chunks, ['']);
        if (stream?.readableEncoding) return apply(bufferText, asBuffer(bytes), []);
        return asBuffer(new Bytes(apply(transferToFixedLength, storage, [])));
      }
    };
  }

  function limitOutput(name) {
    return assign(new Range(name + ' capture exceeds Runtime quota'), {code: 'ERR_QAPLET_LIMIT'});
  }

  function execFile(file, args, options, callback) {
    if (typeof args === 'function') { callback = args; args = options = undefined; }
    else if (args != null && !isArray(args) && typeof args === 'object') {
      callback = options; options = args; args = undefined;
    }
    if (typeof options === 'function') { callback = options; options = undefined; }
    if (options != null && (typeof options !== 'object' || isArray(options)))
      invalid('ERR_INVALID_ARG_TYPE', 'execFile options must be an object');
    if (callback != null && typeof callback !== 'function')
      invalid('ERR_INVALID_ARG_TYPE', 'execFile callback must be a function');
    const {timeout = 0, maxBuffer = 1048576, encoding, signal, killSignal, ...spawnOptions} =
      {__proto__: null, encoding: 'utf8', ...options};
    if (timeout != null && !(isInteger(timeout) && timeout >= 0))
      throw assign(new Range('Invalid timeout'), {code: 'ERR_OUT_OF_RANGE'});
    if (maxBuffer != null && !(typeof maxBuffer === 'number' && maxBuffer >= 0))
      throw assign(new Range('Invalid maxBuffer'), {code: 'ERR_OUT_OF_RANGE'});
    if (signal !== undefined && (signal === null || typeof signal !== 'object' || !('aborted' in signal)))
      invalid('ERR_INVALID_ARG_TYPE', 'Invalid AbortSignal');
    if (killSignal != null && typeof killSignal !== 'string' && typeof killSignal !== 'number')
      invalid('ERR_INVALID_ARG_TYPE', 'Invalid kill signal');
    for (const key of ['serialization', 'ipc', 'input'])
      if (spawnOptions[key] !== undefined) unsupported(key);
    const termination = killSignal == null ? defaultSignal :
      signalNumber(typeof killSignal === 'string' ? apply(toUpperCase, killSignal, []) : killSignal);
    const decoder = isEncoding(encoding) ? encoding : undefined;
    return launch(file, args, spawnOptions, (child, passed) => {
      const stdout = child.stdout, stderr = child.stderr;
      const subscriptions = [];
      let out, err, cause, timer, listening, active, stopped, settled;
      let aborted = signal?.aborted;

      function releaseSignal() {
        if (!listening) return;
        listening = false;
        abort.rollback(signal, onAbort);
      }
      function clearTimer() {
        if (!timer) return;
        unschedule(timer);
        timer = undefined;
      }
      function releaseCapture() {
        out = err = undefined;
        try { releaseSignal(); }
        finally { clearTimer(); }
      }
      function dispose() {
        settled = true;
        try { releaseCapture(); }
        finally {
          while (subscriptions.length) {
            const [target, event, listener] = apply(pop, subscriptions, []);
            try { apply(removeListener, target, [event, listener]); }
            catch { /* A removal hook must not interrupt retirement of the other registrations. */ }
          }
        }
      }
      function subscribe(target, event, listener) {
        if (!target) return;
        apply(push, subscriptions, [[target, event, listener]]);
        if (event === 'data') target.on(event, listener);
        else apply(on, target, [event, listener]);
      }
      function settle(code, childSignal) {
        if (settled) return;
        settled = true;
        const capturedOut = callback && out.take(), capturedErr = callback && err.take();
        releaseCapture();
        if (!callback) return;
        if (!cause && code === 0 && childSignal === null) {
          callback(null, capturedOut, capturedErr);
          return;
        }
        const cmd = passed.length ? file + ' ' + apply(join, passed, [' ']) : file;
        const error = cause ?? assign(new ErrorType('Command failed: ' + cmd), {
          code, signal: childSignal, killed: child.killed || stopped
        });
        error.cmd = cmd;
        callback(error, capturedOut, capturedErr);
      }
      function closeOutput() {
        stdout?.destroy();
        stderr?.destroy();
      }
      function failed(error) {
        if (settled) return;
        cause = error;
        closeOutput();
        settle();
      }
      function stop(error) {
        if (!active || settled || stopped) return;
        stopped = true;
        cause = error;
        clearTimer();
        closeOutput();
        try { sendSignal(child, termination); }
        catch (killError) { failed(cause ?? killError); }
      }
      function onAbort() {
        aborted = true;
        if (!active || settled) return;
        let error;
        try {
          if (!sendSignal(child, defaultSignal)) return;
          error = new ErrorType('The operation was aborted', {cause: signal.reason});
          error.name = 'AbortError';
          error.code = 'ABORT_ERR';
        } catch (killError) { error = killError; }
        apply(emit, child, ['error', error]);
      }
      const execution = {
        dispose, exited: releaseSignal,
        activate() { active = true; if (aborted) defer(onAbort); }
      };
      try {
        out = captureOutput(stdout, 'stdout', limits[0], maxBuffer ?? 0, decoder, stop);
        err = captureOutput(stderr, 'stderr', limits[1], maxBuffer ?? 0, decoder, stop);
        subscribe(child, 'close', settle);
        subscribe(child, 'error', failed);
        subscribe(stdout, 'data', chunk => { if (!settled && !stopped) out.data(chunk); });
        subscribe(stderr, 'data', chunk => { if (!settled && !stopped) err.data(chunk); });
        subscribe(stdout, 'error', stop);
        subscribe(stderr, 'error', stop);
        if (signal && !aborted) {
          listening = true;
          abort.listen(signal, onAbort, true);
          aborted ||= signal.aborted;
        }
        if (timeout > 0) timer = schedule(stop, timeout);
      } catch (error) {
        try { dispose(); } catch { /* Keep the admission error. */ }
        throw error;
      }
      return execution;
    });
  }

  // The module only receives api. Desktop captures the original spawn and
  // can identify its own live child without accepting an application PID.
  return {api: {ChildProcess, spawn, execFile}, desktop: {spawn, identify}};
})
