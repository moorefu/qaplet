// SPDX-License-Identifier: MIT
(function(compression, Buffer, stream, util, process, crypto, entropy, defer) {
  'use strict';
  // This factory is part of the optional Network build. Nothing here owns a socket.
  const {createCodec} = compression;
  const {Duplex} = stream;
  const {setImmediate, clearImmediate} = globalThis;
  const {ArrayBuffer: Backing, Error: CodecError} = globalThis;
  const wrap = Buffer.from;
  crypto.randomBytes = function randomBytes(size) {
    if (arguments.length !== 1 || typeof size !== 'number') throw new TypeError('Expected size only');
    if (!Number.isInteger(size) || size < 0 || size > 4096) throw new RangeError('Random byte limit');
    const result = new Backing(size);
    if (size) entropy(result);
    return wrap(result);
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
  const querystring = {parse, decode:parse, stringify, encode:stringify, escape, unescape};

  // Never silently accept options that change the encoded wire format.
  function open(mode, options = {}, signal) {
    if (!options || typeof options !== 'object') throw new TypeError('Expected codec options');
    for (const key of Object.keys(options)) {
      if (key !== 'maxOutputLength' && key !== 'signal')
        throw new TypeError('Unsupported zlib option: ' + key);
    }
    return createCodec(mode, {maxOutputBytes:options.maxOutputLength, signal});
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
    const marker = Buffer.alloc(0);
    const signal = options?.signal;
    const codec = open(mode, options, signal);
    // Duplex provides just one demand gate. A Transform would park the
    // write again if a final block exactly filled the readable queue.
    // One outstanding write owns one iterator. Each next() borrows
    // the input only during a synchronous native step. Pause at readable HWM.
    let pending, steps = 0;
    function pump(owner) {
      const op = pending;
      if (!op || op.active || op.ticket) return;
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
      op.done(error);
    }
    function start(owner, chunk, action, done) {
      pending = {cursor:codec.steps(chunk, action), done, active:false, action};
      pump(owner);
    }
    try {
      const result = new Duplex({
        signal,
        read() { pump(this); },
        write(chunk, encoding, done) { start(this, chunk, chunk === marker ? 'flush' : 'write', done); },
        final(done) { start(this, marker, 'finish', done); },
        destroy(error, done) {
          const op = pending;
          pending = undefined;
          if (op?.ticket) clearImmediate(op.ticket);
          codec.close();
          // Earlier synchronous successes are already queued on the stream
          // checkpoint. Retire this write after them and before close.
          if (op) {
            const reason = error ?? new CodecError('Codec destroyed');
            defer(() => op.done(reason));
          }
          done(error);
        }
      });
      if (mode === 'gzip' || mode === 'deflate' || mode === 'deflateRaw') {
        result.flush = (kind, callback) => {
          if (kind !== 2) throw new RangeError('Only explicit Z_SYNC_FLUSH supported');
          result.write(marker, callback);
        };
      }
      return result;
    } catch (error) { codec.close(); throw error; }
  }
  const zlib = {constants:Object.freeze({Z_NO_FLUSH:0, Z_SYNC_FLUSH:2, Z_FINISH:4})};
  for (const mode of ['gzip','gunzip','deflate','inflate','deflateRaw','inflateRaw']) {
    zlib[mode + 'Sync'] = (bytes, options) => sync(mode, bytes, options);
    zlib['create' + mode[0].toUpperCase() + mode.slice(1)] = options => transform(mode, options);
  }
  return {assert, strictAssert, querystring, console:globalThis.console, zlib};
})
