// SPDX-License-Identifier: MIT
(function(compression, Buffer, stream, util, process, crypto, entropy, defer) {
  'use strict';
  // This factory is part of the optional Network build. Nothing here owns a socket.
  const {createCodec} = compression;
  const {Duplex} = stream;
  const {setImmediate, clearImmediate} = globalThis;
  const {ArrayBuffer: Backing, Error: RuntimeError} = globalThis;

  // Patch 0013 selects the cutoff by function identity and emits text only.
  // Names and paths are unescaped. These locations are for diagnostics, and
  // cannot recover receivers, function objects or the origin of eval code.
  class CallSite {
    #text;
    #name;
    #file;
    #line;
    #column;
    #native;
    constructor(text) {
      this.#text = text;
      const start = text.indexOf(' (');
      const name = start < 0 ? text : text.slice(0, start);
      this.#name = name === '<anonymous>' ? null : name;
      const location = start < 0 || !text.endsWith(')') ? '' : text.slice(start + 2, -1);
      const position = /:(\d+):(\d+)$/.exec(location);
      this.#native = location === 'native';
      this.#file = position ? location.slice(0, position.index) : (this.#native ? null : location || null);
      this.#line = position ? Number(position[1]) : null;
      this.#column = position ? Number(position[2]) : null;
    }
    getFileName() { return this.#file; }
    getLineNumber() { return this.#line; }
    getColumnNumber() { return this.#column; }
    getFunctionName() { return this.#name; }
    isNative() { return this.#native; }
    isEval() { return this.#file === '<input>'; }
    getEvalOrigin() { return undefined; }
    getThis() { return undefined; }
    toString() { return this.#text; }
  }

  const capture = RuntimeError.captureStackTrace;
  const {defineProperty, isExtensible} = Object;
  let formatting = false;
  const {captureStackTrace} = {
    captureStackTrace(target, cutoff) {
      if (!isExtensible(target)) throw new TypeError('Stack trace target must be extensible');
      const limit = RuntimeError.stackTraceLimit;
      const trace = {};
      capture(trace, typeof cutoff === 'function' ? cutoff : captureStackTrace);
      // Keep the QuickJS string format. Limit at capture, format at first read.
      let value;
      let pending = typeof limit === 'number';
      if (pending) {
        const text = trace.stack;
        let end = 0;
        for (let i = 1; i <= limit && end < text.length; ++i) {
          end = text.indexOf('\n', end) + 1;
          if (!end) break;
        }
        value = text.slice(0, end);
      }
      defineProperty(target, 'stack', {
        configurable:true, enumerable:false,
        get() {
          if (!pending || formatting) return value;
          formatting = true;
          try {
            const prepare = RuntimeError.prepareStackTrace;
            if (typeof prepare === 'function') {
              const sites = [];
              for (const line of value.split('\n')) {
                if (line.startsWith('    at ')) sites.push(new CallSite(line.slice(7)));
              }
              value = Reflect.apply(prepare, RuntimeError, [target, sites]);
            }
            pending = false;
            return value;
          } finally {
            formatting = false;
          }
        },
        set(replacement) { pending = false; value = replacement; }
      });
    }
  };
  if (typeof capture === 'function') {
    RuntimeError.stackTraceLimit = 10;
    RuntimeError.captureStackTrace = captureStackTrace;
  }

  const wrap = Buffer.from;
  const isInteger = Number.isInteger;
  const U8 = Uint8Array, typed = Object.getPrototypeOf(U8.prototype);
  const readView = key => Function.prototype.call.bind(Object.getOwnPropertyDescriptor(typed, key).get);
  const viewTag = readView(Symbol.toStringTag), viewLength = readView('length');
  const copyBytes = Function.prototype.call.bind(U8.prototype.set);
  const entropyLimit = 4096;
  function randomBlock(size) {
    const result = new Backing(size);
    if (size) entropy(result);
    return result;
  }
  crypto.randomBytes = function randomBytes(size) {
    if (arguments.length !== 1 || typeof size !== 'number') throw new TypeError('Expected size only');
    if (!isInteger(size) || size < 0 || size > entropyLimit) throw new RangeError('Random byte limit');
    return wrap(randomBlock(size));
  };
  crypto.randomFillSync = function randomFillSync(buffer, offset = 0, size) {
    if (arguments.length > 3 || viewTag(buffer) !== 'Uint8Array')
      throw new TypeError('Expected a Buffer or Uint8Array and optional offset and size');
    const length = viewLength(buffer);
    if (typeof offset !== 'number' || (size !== undefined && typeof size !== 'number'))
      throw new TypeError('Expected numeric offset and size');
    if (size === undefined) size = length - offset;
    if (!isInteger(offset) || offset < 0 || !isInteger(size) || size < 0 ||
        size > 2 * entropyLimit || size > length - offset)
      throw new RangeError('Random fill range');
    // Stage both blocks before mutation so provider failure leaves the view untouched.
    const first = new U8(randomBlock(size > entropyLimit ? entropyLimit : size));
    const second = size > entropyLimit ? new U8(randomBlock(size - entropyLimit)) : null;
    copyBytes(buffer, first, offset);
    if (second) copyBytes(buffer, second, offset + entropyLimit);
    return buffer;
  };
  Buffer.compare = function compare(left, right) {
    if (!(left instanceof Uint8Array) || !(right instanceof Uint8Array))
      throw new TypeError('Expected Uint8Array');
    return Buffer.prototype.compare.call(left, right);
  };
  const {emitWarning} = process;

  util.deprecate = function deprecate(fn, message, code) {
    if (typeof fn !== 'function' || typeof message !== 'string' ||
        (code !== undefined && typeof code !== 'string')) throw new TypeError('Invalid deprecation');
    let warned = false;
    function wrapper(...args) {
      if (!warned) {
        warned = true;
        emitWarning.call(process, message, 'DeprecationWarning', code);
      }
      if (new.target) return Reflect.construct(fn, args, new.target);
      return Reflect.apply(fn, this, args);
    }
    if (fn.prototype) wrapper.prototype = fn.prototype;
    Object.setPrototypeOf(wrapper, fn);
    return wrapper;
  };

  class AssertionError extends Error {
    constructor({actual, expected, operator, message}) {
      super(message === undefined ? 'Assertion failed: ' + operator : message);
      this.name = 'AssertionError';
      this.code = 'ERR_ASSERTION';
      this.actual = actual;
      this.expected = expected;
      this.operator = operator;
      this.generatedMessage = message === undefined;
    }
  }
  function failCheck(actual, expected, operator, message) {
    if (message instanceof Error) throw message;
    throw new AssertionError({actual, expected, operator, message});
  }
  function ok(value, message) {
    if (!value) failCheck(value, true, '==', message);
  }
  function comparison(operator, predicate) {
    return function check(a, b, message) {
      if (arguments.length < 2) throw new TypeError('Expected actual and expected');
      if (!predicate(a, b)) failCheck(a, b, operator, message);
    };
  }
  const strictEqual = comparison('strictEqual', Object.is);
  const notStrictEqual = comparison('notStrictEqual', (a,b) => !Object.is(a,b));
  const common = {ok, strictEqual, notStrictEqual, AssertionError,
    fail(message) { failCheck(undefined, undefined, 'fail', message); }};
  const strictAssert = Object.assign(function strict(...args) { ok(...args); }, common,
    {equal:strictEqual, notEqual:notStrictEqual});
  strictAssert.strict = strictAssert;
  const assert = Object.assign(ok, common, {strict:strictAssert,
    equal:comparison('==', (a,b) => a == b || (Number.isNaN(a) && Number.isNaN(b))),
    notEqual:comparison('!=', (a,b) => a != b && !(Number.isNaN(a) && Number.isNaN(b)))});

  const escape = encodeURIComponent;
  function unescape(value) {
    const text = String(value);
    try { return decodeURIComponent(text); }
    catch {
      return text.replace(/(?:%[a-f0-9]{2})+/gi, run => Buffer.from(run.replace(/%/g, ''), 'hex').toString());
    }
  }
  function parse(text, sep = '&', eq = '=', options = {}) {
    const result = Object.create(null);
    if (!text || typeof text !== 'string') return result;
    if (!sep || !eq || typeof sep !== 'string' || typeof eq !== 'string')
      throw new TypeError('Expected non-empty separators');
    const {maxKeys = 1000, decodeURIComponent:decode = unescape} = options;
    const part = s => decode(s.replace(/\+/g, ' '));
    let start = 0, n = 0;
    while (start < text.length && (!(maxKeys > 0) || n++ < maxKeys)) {
      let end = text.indexOf(sep, start);
      if (end < 0) end = text.length;
      const pair = text.slice(start, end);
      start = end + sep.length;
      if (!pair) continue;
      const i = pair.indexOf(eq);
      const key = part(i < 0 ? pair : pair.slice(0, i));
      const value = i < 0 ? '' : part(pair.slice(i + eq.length));
      if (!(key in result)) result[key] = value;
      else if (Array.isArray(result[key])) result[key].push(value);
      else result[key] = [result[key], value];
    }
    return result;
  }
  function stringify(obj, sep = '&', eq = '=', options = {}) {
    if (!obj || typeof obj !== 'object') return '';
    const enc = options.encodeURIComponent ?? escape;
    const pairs = [];
    for (const key of Object.keys(obj)) {
      const prefix = enc(key) + eq;
      const input = obj[key];
      for (const v of Array.isArray(input) ? input : [input]) {
        const valid = ['string','boolean','bigint'].includes(typeof v) || Number.isFinite(v);
        pairs.push(prefix + enc(valid ? String(v) : ''));
      }
    }
    return pairs.join(sep);
  }
  // The existing UTF-8 decoder owns only the incomplete scalar between writes.
  // Keep the BOM here. Application codecs decide whether to strip it.
  const {TextDecoder} = globalThis;
  class StringDecoder {
    #decoder;
    constructor(encoding = 'utf8') {
      if (typeof encoding !== 'string' || !/^utf-?8$/i.test(encoding)) {
        const error = new TypeError('StringDecoder supports UTF-8 only');
        error.code = 'ERR_UNKNOWN_ENCODING';
        throw error;
      }
      this.encoding = 'utf8';
      this.#decoder = new TextDecoder('utf-8', {ignoreBOM: true});
    }
    write(input) {
      if (typeof input === 'string') return input;
      if (!Backing.isView(input)) throw new TypeError('Expected an ArrayBuffer view');
      return this.#decoder.decode(input, {stream: true});
    }
    end(input) {
      const tail = input === undefined ? '' : this.write(input);
      return tail + this.#decoder.decode();
    }
  }

  const querystring = {parse, decode:parse, stringify, encode:stringify, escape, unescape};

  const constants = Object.freeze({
    Z_DEFAULT_WINDOWBITS:15, Z_MIN_WINDOWBITS:8, Z_MAX_WINDOWBITS:15,
    Z_NO_FLUSH:0, Z_SYNC_FLUSH:2, Z_FULL_FLUSH:3, Z_FINISH:4
  });
  function invalidOption(key, type) {
    const error = type ? new TypeError('Expected a number for ' + key) :
      new RangeError('Out of range: ' + key);
    error.code = type ? 'ERR_INVALID_ARG_TYPE' : 'ERR_OUT_OF_RANGE';
    return error;
  }
  function windowSize(mode, bits) {
    if ((mode === 'inflate' || mode === 'gunzip') && (bits == null || bits === 0)) return 0;
    if (bits === undefined || Number.isNaN(bits)) return constants.Z_DEFAULT_WINDOWBITS;
    if (typeof bits !== 'number') throw invalidOption('windowBits', true);
    if (bits < (mode === 'gzip' ? 9 : 8) || bits > 15) throw invalidOption('windowBits', false);
    // zlib requires a 9-bit encoder window for raw streams, even for an
    // 8-bit request. Its actual maximum distance then fits in 8 bits.
    return mode === 'deflateRaw' && bits < 9 ? 9 : Math.trunc(bits);
  }
  // Never silently accept options that change the encoded wire format.
  function open(mode, options = {}, signal) {
    if (!options || typeof options !== 'object') throw new TypeError('Expected codec options');
    for (const key of Object.keys(options)) {
      if (key !== 'maxOutputLength' && key !== 'signal' && key !== 'windowBits' &&
          key !== 'highWaterMark' && key !== 'readableHighWaterMark' && key !== 'writableHighWaterMark')
        throw new TypeError('Unsupported zlib option: ' + key);
    }
    return createCodec(mode, {windowBits:windowSize(mode, options.windowBits),
                              maxOutputBytes:options.maxOutputLength, signal});
  }
  function sync(mode, input, options) {
    const bytes = typeof input === 'string' ? Buffer.from(input) : input;
    if (!(bytes instanceof Uint8Array)) throw new TypeError('Expected string or Uint8Array');
    const codec = open(mode, options, options?.signal);
    const out = [];
    const emit = chunk => out.push(chunk);
    try {
      codec.process(bytes, emit);
      codec.finish(emit);
      return Buffer.concat(out);
    } finally { codec.close(); }
  }
  function transform(mode, options) {
    const syncFlush = Buffer.alloc(0), fullFlush = Buffer.alloc(0), reset = Buffer.alloc(0);
    const signal = options?.signal;
    const codec = open(mode, options, signal);
    // Duplex provides just one demand gate. A Transform would park the
    // write again if a final block exactly filled the readable queue.
    // One outstanding write owns one iterator. Each next() borrows
    // the input only during a synchronous native step. Pause at readable HWM.
    let pending, barrier = false, steps = 0;
    function pump(owner) {
      const op = pending;
      if (!op || op.active || op.ticket || barrier) return;
      op.active = true;
      let error;
      try {
        while (!owner.destroyed) {
          // At most eight native steps per turn, even for an eager reader.
          if (steps === 8) {
            op.active = false;
            op.ticket = setImmediate(() => {
              op.ticket = undefined;
              steps = 0;
              if (pending === op) pump(owner);
            });
            return;
          }
          steps++;
          const {value, done} = op.cursor.next();
          if (done) {
            if (op.action === 'finish') owner.push(null);
            break;
          }
          if (value === null) continue;
          if (!owner.push(value) && !owner.destroyed) {
            op.active = false;
            return;
          }
        }
      } catch (e) { error = e; }
      if (op !== pending) return;
      pending = undefined;
      // Writable starts queued successors before delivering callbacks.
      // Keep the next message behind the completed flush's callback.
      if (error || (op.action !== 'flush' && op.action !== 'full')) return op.done(error);
      barrier = true;
      op.done();
      defer(() => {
        barrier = false;
        pump(owner);
      });
    }
    function start(owner, chunk, action, done) {
      pending = {cursor:codec.steps(chunk, action), done, active:false, action};
      pump(owner);
    }
    try {
      const result = new Duplex({
        signal,
        highWaterMark:options?.highWaterMark,
        readableHighWaterMark:options?.readableHighWaterMark,
        writableHighWaterMark:options?.writableHighWaterMark,
        read() { pump(this); },
        write(chunk, encoding, done) {
          const action = chunk === syncFlush ? 'flush' : chunk === fullFlush ? 'full' :
            chunk === reset ? 'reset' : 'write';
          start(this, chunk, action, done);
        },
        final(done) { start(this, syncFlush, 'finish', done); },
        destroy(error, done) {
          const op = pending;
          pending = undefined;
          if (op?.ticket) clearImmediate(op.ticket);
          codec.close();
          // Earlier synchronous successes are already queued on the stream
          // checkpoint. Retire this write after them and before close.
          if (op) {
            const reason = error ?? new RuntimeError('Codec destroyed');
            defer(() => op.done(reason));
          }
          done(error);
        }
      });
      result.flush = (kind, callback) => {
        if (typeof kind === 'function') { callback = kind; kind = undefined; }
        if (kind === undefined) kind = constants.Z_FULL_FLUSH;
        if (!Number.isInteger(kind)) throw invalidOption('flush', true);
        if (kind !== constants.Z_SYNC_FLUSH && kind !== constants.Z_FULL_FLUSH)
          throw invalidOption('flush', false);
        if (result.writableEnded) {
          if (typeof callback === 'function') {
            if (result.writableFinished) defer(callback);
            else stream.finished(result, {readable:false}, callback);
          }
          return;
        }
        result.write(kind === constants.Z_SYNC_FLUSH ? syncFlush : fullFlush, callback);
      };
      result.reset = () => {
        if (!result.writable) throw new RuntimeError('Codec closed');
        result.write(reset);
      };
      result.close = callback => {
        if (callback !== undefined) stream.finished(result, callback);
        result.destroy();
      };
      return result;
    } catch (error) { codec.close(); throw error; }
  }
  const zlib = {};
  Object.defineProperty(zlib, 'constants', {value:constants, enumerable:true});
  for (const key of Object.keys(constants))
    Object.defineProperty(zlib, key, {value:constants[key]});
  for (const mode of ['gzip','gunzip','deflate','inflate','deflateRaw','inflateRaw']) {
    zlib[mode + 'Sync'] = (bytes, options) => sync(mode, bytes, options);
    zlib['create' + mode[0].toUpperCase() + mode.slice(1)] = options => transform(mode, options);
  }
  return {assert, strictAssert, string_decoder:{StringDecoder}, querystring, console:globalThis.console, zlib};
})
