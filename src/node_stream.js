/* SPDX-License-Identifier: MIT */
(function (EventEmitter, buffer, abort, defer, native, byteHighWaterMark, installStdio, ioBlock) {
  'use strict';

  const {apply, construct} = Reflect;
  const {assign, defineProperty, getOwnPropertyDescriptor, setPrototypeOf} = Object;
  const hasInstance = Function.prototype[Symbol.hasInstance];
  const {push, shift, splice, join} = Array.prototype;
  const isView = ArrayBuffer.isView;
  const isInteger = Number.isInteger;
  const lower = String.prototype.toLowerCase;
  const {isEncoding, measureText, fromText, checkInputSize, viewBytes, asBuffer, decodeChunk,
    encoding: canonicalEncoding, slice: sliceBuffer, concat: concatBuffers} = buffer;
  const {listen, remove, rollback} = abort;
  const ErrorType = Error, TypeErrorType = TypeError;
  const {slice: sliceText} = String.prototype;
  const readInteger = parseInt;
  const ignore = () => {};

  const CREATE = 0, CHECK = 1, ACCEPT = 2, RELEASE = 3, RETIRE = 4, REPLACE = 5;
  const invalid = (code, message) => assign(new TypeErrorType(message), {code});
  const failure = (code, message) => assign(new ErrorType(message), {code});
  const destroyedError = () => failure('ERR_STREAM_DESTROYED', 'Stream is destroyed');
  const multipleCallback = () => failure('ERR_MULTIPLE_CALLBACK', 'Callback called multiple times');

  const streamConstruction = Symbol();
  const standardOutput = Symbol();
  let closeObservers;

  function notifyClose(stream) {
    const observers = closeObservers(stream);
    let error;
    for (const observer of observers) {
      try { observer(); }
      catch (cause) { error ??= cause; }
    }
    observers.clear();
    if (error) throw error;
  }

  class Stream extends EventEmitter {
    #record;
    #closeObservers = new Set();

    static {
      closeObservers = stream => typeof stream === 'object' && stream !== null && #closeObservers in stream ?
        stream.#closeObservers : undefined;
    }

    constructor(key, record = undefined, target = undefined) {
      if (key === streamConstruction && target !== undefined) return target;
      const token = key === streamConstruction ? record : native(CREATE);
      super();
      this.#record = token;
    }
  }

  const READ_SIDE = 0, WRITE_SIDE = 1;
  const streamState = () => ({
    constructing: false, destroyed: false, closed: false, closeDelivered: false,
    errored: null, errorEmitted: false
  });

  class Writable extends Stream {
    #state;
    #duplex;
    #prepareWrite;
    #token;
    #queue = [];
    #active = null;
    #flushing = false;
    #length = 0;
    #highWaterMark;
    #objectMode;
    #decodeStrings;
    #defaultEncoding;
    #autoDestroy;
    #emitClose;
    #signal;
    #onAbort;
    #ending = false;
    #finalizing = false;
    #prefinished = false;
    #finished = false;
    #finishScheduled = false;
    #needDrain = false;
    #pendingCallbacks = 0;
    #syncWrites = [];
    #endCallbacks = [];

    constructor(options, key = undefined, target, duplex, prepareWrite) {
      if (key !== streamConstruction) target = duplex = undefined;
      const objectMode = !!options?.objectMode || !!(duplex && options?.writableObjectMode);
      const highWaterMark = options?.highWaterMark ?? (duplex ? options?.writableHighWaterMark : undefined) ??
        (objectMode ? 16 : byteHighWaterMark);
      if (!isInteger(highWaterMark) || highWaterMark < 0)
        throw invalid('ERR_INVALID_ARG_VALUE', 'Invalid highWaterMark');
      const defaultEncoding = options?.defaultEncoding || 'utf8';
      if (!isEncoding(defaultEncoding))
        throw invalid('ERR_UNKNOWN_ENCODING', 'Unknown default encoding');
      const signal = options?.signal;
      if (signal !== undefined && (signal === null || typeof signal !== 'object' || !('aborted' in signal)))
        throw invalid('ERR_INVALID_ARG_TYPE', 'Invalid signal');

      const token = duplex?.token ?? native(CREATE);
      super(streamConstruction, token, target);
      this.#token = token;
      this.#duplex = duplex;
      this.#state = duplex?.state ?? streamState();
      if (duplex) {
        duplex.fail = (error, deferred) => this.#fail(error, deferred);
        duplex.retire = () => this.#retireIfClosed();
        duplex.readEnded = () => this.#maybeAutoDestroy();
      }
      try {
        this.#objectMode = objectMode;
        this.#highWaterMark = highWaterMark;
        this.#defaultEncoding = defaultEncoding;
        this.#decodeStrings = options?.decodeStrings !== false;
        this.#autoDestroy = options?.autoDestroy !== false;
        this.#emitClose = options?.emitClose !== false;
        if (key === standardOutput) this.#prepareWrite = prepareWrite;
        for (const name of ['construct', 'write', 'writev', 'final', 'destroy']) {
          const hook = options?.[name];
          if (typeof hook === 'function')
            defineProperty(this, '_' + name, {value: hook, writable: true, configurable: true, enumerable: true});
        }
        this.#state.constructing = typeof this._construct === 'function';
        if (signal !== undefined) this.#attachSignal(signal);
        if (this.#state.constructing) defer(() => this.#construct());
      } catch (error) {
        if (this.#signal) rollback(this.#signal, this.#onAbort);
        if (!duplex) native(RETIRE, token);
        throw error;
      }
    }

    static [Symbol.hasInstance](value) {
      return apply(hasInstance, this, [value]) ||
        (this === Writable && typeof value === 'object' && value !== null && #token in value);
    }

    get writable() { return !this.#ending && !this.#state.destroyed && !this.#state.errored; }
    get writableLength() { return this.#length; }
    get writableHighWaterMark() { return this.#highWaterMark; }
    get writableObjectMode() { return this.#objectMode; }
    get writableNeedDrain() { return !this.#state.destroyed && !this.#ending && this.#needDrain; }
    get writableEnded() { return this.#ending; }
    get writableFinished() { return this.#finished; }
    get destroyed() { return this.#state.destroyed; }
    get closed() { return this.#state.closed; }
    get errored() { return this.#state.errored; }

    setDefaultEncoding(encoding) {
      if (!isEncoding(encoding)) throw invalid('ERR_UNKNOWN_ENCODING', 'Unknown default encoding');
      this.#defaultEncoding = apply(lower, encoding, []);
      return this;
    }

    _write(chunk, encoding, callback) {
      if (typeof this._writev === 'function') this._writev([{chunk, encoding}], callback);
      else throw failure('ERR_METHOD_NOT_IMPLEMENTED', '_write is not implemented');
    }

    _destroy(error, callback) { callback(error); }

    write(chunk, encoding, callback) {
      if (typeof encoding === 'function') { callback = encoding; encoding = null; }
      if (typeof callback !== 'function') callback = ignore;
      const entry = this.#describe(chunk, encoding, callback);
      const error = this.#writeError();
      if (error) {
        defer(() => callback(error));
        if (!this.#state.destroyed) this.#fail(error, true);
        return false;
      }
      if (this.#state.errored) {
        defer(() => callback(this.#state.errored));
        return false;
      }
      this.#accept(entry);
      const ready = this.#length === 0 || this.#length < this.#highWaterMark;
      if (!ready) this.#needDrain = true;
      return ready && !this.#state.destroyed && !this.#state.errored;
    }

    end(chunk, encoding, callback) {
      if (typeof chunk === 'function') { callback = chunk; chunk = undefined; }
      else if (typeof encoding === 'function') { callback = encoding; encoding = null; }
      let error = null;
      if (chunk != null) {
        const entry = this.#describe(chunk, encoding, ignore);
        error = this.#writeError();
        if (error) {
          if (!this.#state.destroyed) this.#fail(error, true);
        } else if (!this.#state.errored) this.#accept(entry);
      }
      if (!error && !this.#ending && !this.#state.destroyed && !this.#state.errored) {
        this.#ending = true;
        this.#maybeFinish();
      } else if (!error && this.#finished) {
        error = failure('ERR_STREAM_ALREADY_FINISHED', 'Stream is already finished');
      }
      if (typeof callback === 'function') {
        error ??= this.#state.errored;
        if (!error && this.#state.destroyed && !this.#active) error = destroyedError();
        if (error) defer(() => callback(error));
        else apply(push, this.#endCallbacks, [callback]);
      }
      return this;
    }

    #writeError() {
      if (this.#ending) return failure('ERR_STREAM_WRITE_AFTER_END', 'Write after end');
      if (this.#state.destroyed) return destroyedError();
      return null;
    }

    destroy(error) {
      if (this.#state.destroyed) return this;
      this.#state.destroyed = true;
      this.#duplex?.discardDecoderTail();
      if (error && !this.#state.errored) this.#state.errored = error;
      if (!this.#state.constructing) this.#startDestroy(error ?? null);
      return this;
    }

    #attachSignal(signal) {
      const onAbort = () => this.destroy(abortError(signal.reason));
      if (signal.aborted) onAbort();
      else {
        this.#signal = signal;
        this.#onAbort = onAbort;
        listen(signal, onAbort);
      }
    }

    #detachSignal() {
      if (!this.#signal) return;
      const signal = this.#signal;
      const onAbort = this.#onAbort;
      this.#signal = this.#onAbort = undefined;
      try { remove(signal, onAbort); }
      finally { rollback(signal, onAbort); }
    }

    #describe(chunk, encoding, callback) {
      if (chunk === null) throw invalid('ERR_STREAM_NULL_VALUES', 'May not write null');
      if (this.#objectMode)
        return {chunk, encoding, callback, length: 1, bytes: 0, decode: false, view: false};
      encoding = encoding || this.#defaultEncoding;
      if (encoding !== 'buffer' && !isEncoding(encoding))
        throw invalid('ERR_UNKNOWN_ENCODING', 'Unknown encoding');
      if (typeof chunk === 'string') {
        if (encoding === 'buffer') throw invalid('ERR_UNKNOWN_ENCODING', 'Unknown encoding');
        const decode = this.#decodeStrings;
        const bytes = measureText(chunk, decode ? encoding : 'utf8');
        return {chunk, encoding, callback, length: decode ? bytes : chunk.length, bytes, decode, view: false};
      }
      if (isView(chunk)) {
        const length = viewBytes(chunk);
        return {chunk, encoding: 'buffer', callback, length, bytes: length, decode: false, view: true};
      }
      throw invalid('ERR_INVALID_ARG_TYPE', 'Chunk must be a string, Buffer or ArrayBuffer view');
    }

    #accept(entry) {
      native(CHECK, this.#token, WRITE_SIDE, entry.bytes, this.#objectMode);
      if (entry.decode) {
        entry.chunk = fromText(entry.chunk, entry.encoding);
        entry.encoding = 'buffer';
      } else if (entry.view) entry.chunk = asBuffer(entry.chunk);
      if (this.#prepareWrite) entry.operation = this.#prepareWrite(entry.chunk, entry.bytes);
      native(ACCEPT, this.#token, WRITE_SIDE, entry.bytes, this.#objectMode);
      this.#length += entry.length;
      this.#pendingCallbacks++;
      apply(push, this.#queue, [entry]);
      this.#flush();
    }

    #construct() {
      let settled = false;
      const complete = error => defer(() => {
        if (settled) { this.#fail(error ?? multipleCallback(), true); return; }
        settled = true;
        this.#state.constructing = false;
        if (this.#state.destroyed) this.#startDestroy(this.#state.errored ?? error ?? null);
        else if (error) this.#fail(error, true);
        else {
          this.#flush();
          this.#maybeFinish();
          this.#duplex?.refill();
        }
      });
      try { this._construct(complete); }
      catch (error) { complete(error); }
    }

    #flush() {
      if (this.#state.constructing || this.#flushing || this.#state.destroyed || this.#state.errored) return;
      this.#flushing = true;
      try {
        while (!this.#active && !this.#state.destroyed && !this.#state.errored && this.#queue.length) {
          const vector = !this.#prepareWrite && this.#queue.length > 1 && typeof this._writev === 'function';
          const entries = vector ? apply(splice, this.#queue, [0]) : [apply(shift, this.#queue, [])];
          this.#writeBatch(entries, vector);
        }
      } finally {
        this.#flushing = false;
      }
    }

    #writeBatch(entries, vector) {
      let synchronous = true;
      // The stream owns the batch until the hook settles, including when a
      // hook drops its completion function. Stale callbacks own no payload.
      const active = {entries};
      this.#active = active;
      const done = error => {
        if (this.#active !== active) { this.#fail(multipleCallback(), true); return; }
        const batch = active.entries;
        active.entries = null;
        this.#active = null;
        if (error && !this.#state.errored) this.#state.errored = error;
        const callbacks = [];
        for (const entry of batch) {
          this.#length -= entry.length;
          native(RELEASE, this.#token, WRITE_SIDE, entry.bytes);
          entry.chunk = undefined;
          apply(push, callbacks, [entry.callback]);
        }
        if (!error) this.#flush();
        if (synchronous) {
          if (!this.#syncWrites.length) defer(() => this.#deliverSyncWrites());
          apply(push, this.#syncWrites, [{callbacks, error}]);
        } else this.#afterWrite(callbacks, error, false);
      };
      try {
        if (vector) {
          const chunks = [];
          for (const {chunk, encoding} of entries) apply(push, chunks, [{chunk, encoding}]);
          this._writev(chunks, done);
        } else {
          const {chunk, encoding, operation} = entries[0];
          if (this.#prepareWrite) {
            if (operation) {
              apply(then, operation.promise, [() => defer(done), error => defer(() => done(error))]);
              operation.start();
            } else done();
          } else this._write(chunk, encoding, done);
        }
      } finally {
        synchronous = false;
      }
    }

    #deliverSyncWrites() {
      const writes = this.#syncWrites;
      this.#syncWrites = [];
      for (const {callbacks, error} of writes) this.#afterWrite(callbacks, error, true);
    }

    #afterWrite(callbacks, error, synchronous) {
      if (!error && !this.#ending && !this.#state.destroyed && !this.#state.errored && !this.#length && this.#needDrain) {
        this.#needDrain = false;
        this.emit('drain');
      }
      this.#pendingCallbacks -= callbacks.length;
      try {
        for (const callback of callbacks) callback(error || null);
      } catch (thrown) {
        // A throwing callback can interrupt cancellation of the remaining
        // queue. Retire only when the closed stream owns no more entries.
        this.#retireIfClosed();
        throw thrown;
      }
      if (error && !this.#state.destroyed) {
        if (!synchronous) this.#finishCallbacks(this.#state.errored);
        this.#fail(this.#state.errored);
      }
      if (this.#state.destroyed) this.#abandonQueued();
      else this.#maybeFinish();
    }

    #maybeFinish() {
      if (!this.#ending || this.#state.errored || this.#state.destroyed || this.#state.constructing ||
          this.#active || this.#queue.length) return;
      if (!this.#prefinished && !this.#finalizing) {
        if (typeof this._final === 'function') {
          this.#finalizing = true;
          let settled = false;
          let synchronous = true;
          const complete = error => {
            if (settled) { this.#fail(multipleCallback(), true); return; }
            settled = true;
            this.#finalizing = false;
            if (this.#state.destroyed) { this.#retireIfClosed(); return; }
            if (error) {
              this.#finishCallbacks(error);
              this.#fail(error, synchronous);
            } else this.#prefinish();
          };
          try { this._final(complete); }
          catch (error) { if (settled) throw error; complete(error); }
          finally { synchronous = false; }
        } else this.#prefinish();
      }
      this.#scheduleFinish();
    }

    #prefinish() {
      this.#prefinished = true;
      this.#duplex?.beforePrefinish?.();
      this.emit('prefinish');
      this.#scheduleFinish();
    }

    #scheduleFinish() {
      if (this.#finishScheduled || !this.#prefinished || this.#pendingCallbacks) return;
      this.#finishScheduled = true;
      defer(() => {
        if (this.#state.destroyed || this.#state.errored) return;
        this.#finished = true;
        if (!this.#duplex || this.readableEnded) this.#detachSignal();
        this.#finishCallbacks(null);
        this.emit('finish');
        this.#maybeAutoDestroy();
      });
    }

    #maybeAutoDestroy() {
      if (!this.#finished || (this.#duplex && !this.readableEnded)) return;
      this.#detachSignal();
      if (this.#autoDestroy) this.destroy();
    }

    #finishCallbacks(error) {
      const callbacks = this.#endCallbacks;
      this.#endCallbacks = [];
      for (const callback of callbacks) callback(error);
    }

    #fail(error, deferEvent = false) {
      if (this.#state.destroyed) return;
      if (!this.#state.errored) this.#state.errored = error;
      if (this.#autoDestroy || this.#state.constructing) this.destroy(this.#state.errored);
      else {
        const deliver = () => {
          this.#abandonQueued();
          this.#emitError(this.#state.errored);
        };
        if (deferEvent) defer(deliver);
        else deliver();
      }
    }

    #emitError(error) {
      if (!error || this.#state.errorEmitted) return;
      this.#state.errorEmitted = true;
      this.emit('error', error);
    }

    #startDestroy(error) {
      this.#duplex?.cancelWrite?.();
      let settled = false;
      const complete = destroyError => {
        if (settled) return;
        settled = true;
        this.#state.closed = true;
        const reported = destroyError;
        if (!this.#state.errored && reported) this.#state.errored = reported;
        defer(() => {
          try {
            this.#detachSignal();
            this.#abandonQueued();
            this.#emitError(reported);
            if (this.#duplex) this.#state.closeDelivered = true;
            if (this.#emitClose) this.emit('close');
          } finally {
            this.#state.closeDelivered = true;
            this.#retireIfClosed();
            notifyClose(this);
          }
        });
      };
      try { this._destroy(error, complete); }
      catch (error) { if (settled) throw error; complete(error); }
    }

    #abandonQueued() {
      if (this.#active) return;
      const queue = this.#queue;
      this.#queue = [];
      const error = this.#state.errored ?? destroyedError();
      for (const entry of queue) {
        this.#length -= entry.length;
        this.#pendingCallbacks--;
        native(RELEASE, this.#token, WRITE_SIDE, entry.bytes);
        entry.chunk = undefined;
      }
      this.#retireIfClosed();
      for (const entry of queue) entry.callback(error);
      this.#finishCallbacks(error);
    }

    #retireIfClosed() {
      if (this.#state.closeDelivered && !this.#state.constructing && !this.#finalizing &&
          !this.#active && !this.#queue.length &&
          (!this.#duplex || (!this.#duplex.flushing && this.#duplex.canRetire())))
        native(RETIRE, this.#token);
    }
  }

  class ReadableStream extends Stream {
    #state;
    #duplex;
    #token;
    #head = null;
    #tail = null;
    #length = 0;
    #bytes = 0;
    #pending = [];
    #encoding = null;
    #decoderName = null;
    #highWaterMark;
    #objectMode;
    #defaultEncoding;
    #autoDestroy;
    #emitClose;
    #signal;
    #onAbort;
    #reading = false;
    #synchronous = true;
    #flowing = null;
    #paused = null;
    #readableListening = false;
    #needReadable = false;
    #readableScheduled = false;
    #refillScheduled = false;
    #resumeScheduled = false;
    #eof = false;
    #endScheduled = false;
    #ended = false;
    #retired = false;
    #pipes = [];

    constructor(options, duplex) {
      const objectMode = !!options?.objectMode || !!(duplex && options?.readableObjectMode);
      const highWaterMark = options?.highWaterMark ?? (duplex ? options?.readableHighWaterMark : undefined) ??
        (objectMode ? 16 : byteHighWaterMark);
      if (!isInteger(highWaterMark) || highWaterMark < 0)
        throw invalid('ERR_INVALID_ARG_VALUE', 'Invalid highWaterMark');
      const encoding = options?.encoding || null;
      const decoderName = encoding === null ? null : canonicalEncoding(encoding);
      const signal = duplex ? undefined : options?.signal;
      if (signal !== undefined && (signal === null || typeof signal !== 'object' || !('aborted' in signal)))
        throw invalid('ERR_INVALID_ARG_TYPE', 'Invalid signal');
      const token = native(CREATE);
      super(streamConstruction, token);
      this.#token = token;
      this.#duplex = duplex;
      this.#state = duplex?.state ?? streamState();
      if (duplex) {
        duplex.token = token;
        duplex.refill = () => this.#scheduleRefill();
        duplex.discardDecoderTail = () => {
          const bytes = this.#pending.length;
          if (!bytes) return;
          // A destroyed Duplex rejects late EOF, so its decoder tail cannot be read.
          native(RELEASE, this.#token, READ_SIDE, bytes);
          this.#pending.length = 0;
        };
        duplex.canRetire = () => !this.#head && !this.#pending.length;
        duplex.atEof = () => this.#eof;
        this.#synchronous = !duplex.transform;
      }
      try {
        this.#objectMode = objectMode;
        this.#highWaterMark = highWaterMark;
        this.#encoding = encoding;
        this.#decoderName = decoderName;
        this.#defaultEncoding = options?.defaultEncoding || 'utf8';
        this.#autoDestroy = options?.autoDestroy !== false;
        this.#emitClose = options?.emitClose !== false;
        for (const name of duplex ? ['read'] : ['construct', 'read', 'destroy']) {
          const hook = options?.[name];
          if (typeof hook === 'function')
            defineProperty(this, '_' + name, {value: hook, writable: true, configurable: true, enumerable: true});
        }
        this.#state.constructing = !duplex && typeof this._construct === 'function';
        if (signal !== undefined) this.#attachSignal(signal);
        if (this.#state.constructing) defer(() => this.#construct());
      } catch (error) {
        if (this.#signal) rollback(this.#signal, this.#onAbort);
        native(RETIRE, token);
        throw error;
      }
    }

    get readable() { return !this.#state.destroyed && !this.#state.errored && !this.#ended; }
    get readableLength() { return this.#length; }
    get readableHighWaterMark() { return this.#highWaterMark; }
    get readableObjectMode() { return this.#objectMode; }
    get readableEncoding() { return this.#encoding; }
    get readableFlowing() { return this.#flowing; }
    get readableEnded() { return this.#ended; }
    get destroyed() { return this.#state.destroyed; }
    get closed() { return this.#state.closed; }
    get errored() { return this.#state.errored; }

    _read() { throw failure('ERR_METHOD_NOT_IMPLEMENTED', '_read is not implemented'); }
    _destroy(error, callback) { callback(error); }

    push(chunk, encoding) {
      if (chunk === null) {
        if (this.#state.destroyed && this.#duplex) return false;
        if (!this.#eof) {
          if (this.#pending.length) this.#storeDecoded(decodeChunk(this.#decoderName, this.#pending, null, true), false);
          this.#reading = false;
          this.#eof = true;
          this.#retireIfEmpty();
          if (this.#synchronous) this.#scheduleReadable();
          else {
            this.#needReadable = false;
            this.#emitReadable();
          }
        }
        return false;
      }
      let bytes = 0;
      let text = false;
      if (!this.#objectMode) {
        if (typeof chunk === 'string') {
          encoding ||= this.#defaultEncoding;
          text = this.#encoding === encoding;
          bytes = measureText(chunk, text ? 'utf8' : encoding);
        } else if (isView(chunk)) bytes = viewBytes(chunk);
        else if (chunk !== undefined) {
          const error = invalid('ERR_INVALID_ARG_TYPE', 'Chunk must be a string, Buffer or ArrayBuffer view');
          this.#fail(error);
          return false;
        }
        if (!bytes) {
          this.#reading = false;
          this.#scheduleRefill();
          return this.#canPush();
        }
      }
      if (this.#eof) {
        this.#fail(failure('ERR_STREAM_PUSH_AFTER_EOF', 'Push after EOF'));
        return false;
      }
      if (this.#state.destroyed || this.#state.errored) return false;

      const direct = this.#flowing === true && !this.#synchronous && !this.#length && this.listenerCount('data') > 0;
      let entry;
      if (!this.#objectMode && !text) {
        // Decode work has the per-Buffer input bound. Only its output and
        // pending bytes compete with retained queue data.
        if (this.#decoderName) checkInputSize(bytes);
        else native(CHECK, this.#token, READ_SIDE, bytes, false);
        const data = typeof chunk === 'string' ? fromText(chunk, encoding) : asBuffer(chunk);
        if (this.#decoderName) entry = this.#storeDecoded(decodeChunk(this.#decoderName, this.#pending, data, false), direct);
        else entry = this.#store(data, bytes, bytes, direct);
      } else entry = this.#store(chunk, this.#objectMode ? 1 : chunk.length, bytes, direct);
      this.#reading = false;
      if (entry) {
        if (direct) this.emit('data', entry.chunk);
        else if (this.#needReadable) this.#scheduleReadable();
      }
      this.#scheduleRefill();
      return this.#canPush();
    }

    #canPush() { return !this.#eof && (this.#length < this.#highWaterMark || !this.#length); }

    #store(chunk, length, bytes, direct) {
      const entry = {chunk, length, bytes, next: null};
      native(direct ? CHECK : ACCEPT, this.#token, READ_SIDE, bytes, this.#objectMode);
      if (!direct) this.#append(entry);
      return entry;
    }

    #append(entry) {
      if (this.#tail) this.#tail.next = entry;
      else this.#head = entry;
      this.#tail = entry;
      this.#bytes += entry.bytes;
      this.#length += entry.length;
    }

    #storeDecoded(result, direct) {
      const {text, pending} = result;
      const bytes = text.length ? measureText(text, 'utf8') : 0;
      const oldBytes = this.#pending.length;
      const oldItems = oldBytes ? 1 : 0;
      const entry = text.length ? {chunk: text, length: this.#objectMode ? 1 : text.length, bytes, next: null} : null;
      if (direct && entry) native(CHECK, this.#token, READ_SIDE, bytes + pending.length, this.#objectMode,
        1 + !!pending.length, oldBytes, oldItems);
      native(REPLACE, this.#token, READ_SIDE, (direct ? 0 : bytes) + pending.length, this.#objectMode,
        (entry && !direct ? 1 : 0) + !!pending.length, oldBytes, oldItems);
      this.#pending = pending;
      if (entry && !direct) this.#append(entry);
      return entry;
    }

    setEncoding(encoding) {
      const name = canonicalEncoding(encoding ?? undefined);
      let pending = [], content = '', items = 0;
      for (let entry = this.#head; entry; entry = entry.next) {
        const {chunk} = entry;
        items++;
        if (typeof chunk === 'string') content += chunk;
        else {
          if (!isView(chunk)) throw invalid('ERR_INVALID_ARG_TYPE', 'Chunk must be a string, Buffer or ArrayBuffer view');
          const next = decodeChunk(name, pending, asBuffer(chunk), false);
          pending = next.pending;
          content += next.text;
        }
      }
      if (this.#eof && pending.length) {
        content += decodeChunk(name, pending, null, true).text;
        pending = [];
      } else if (this.#duplex && this.#state.destroyed) pending.length = 0;
      const bytes = measureText(content, 'utf8');
      const oldPending = this.#pending.length;
      const length = this.#objectMode ? +!!content : content.length;
      const entry = length ? {chunk: content, length, bytes, next: null} : null;
      if (!this.#state.closeDelivered || this.#head || this.#pending.length) native(REPLACE, this.#token, READ_SIDE, bytes + pending.length, this.#objectMode,
        !!entry + !!pending.length, this.#bytes + oldPending, items + !!oldPending);
      this.#encoding = this.#decoderName = name;
      this.#pending = pending;
      this.#head = this.#tail = entry;
      this.#bytes = bytes;
      this.#length = length;
      this.#retireIfEmpty();
      return this;
    }

    read(size) {
      const requested = size === undefined ? NaN : isInteger(size) ? size : readInteger(size, 10);
      if (requested > this.#highWaterMark) {
        if (requested > 0x40000000)
          throw assign(new RangeError('Read size exceeds maximum'), {code: 'ERR_OUT_OF_RANGE'});
        this.#highWaterMark = 2 ** Math.ceil(Math.log2(requested));
      }
      if (requested !== 0) this.#readableScheduled = false;
      if (requested === 0 && this.#needReadable &&
          (this.#eof || this.#length >= (this.#highWaterMark || 1))) {
        if (this.#eof && !this.#length) this.#scheduleEnd();
        else this.#scheduleReadable();
        return null;
      }
      let count = this.#count(requested);
      if (!count && this.#eof) {
        if (!this.#length) this.#scheduleEnd();
        return null;
      }
      if (!this.#reading && !this.#state.constructing && !this.#eof && !this.#state.destroyed && !this.#state.errored &&
          (this.#needReadable || !this.#length || this.#length - count < this.#highWaterMark)) {
        const before = this.#length;
        this.#reading = this.#synchronous = true;
        if (!this.#length) this.#needReadable = true;
        try { this._read(this.#highWaterMark); }
        catch (error) { this.#fail(error); }
        finally { this.#synchronous = false; }
        if (!this.#reading || this.#length !== before) count = this.#count(requested);
      }
      const result = count ? this.#take(count) : null;
      if (!this.#eof && (result === null ? this.#length <= this.#highWaterMark : !this.#length))
        this.#needReadable = true;
      if (!this.#length && this.#eof && requested !== count) this.#scheduleEnd();
      if (result !== null && !this.#state.errorEmitted && !this.#state.closeDelivered) this.emit('data', result);
      return result;
    }

    #count(requested) {
      if (requested <= 0 || !this.#length) return 0;
      if (this.#objectMode) return 1;
      if (requested !== requested) return this.#flowing ? this.#head.length : this.#length;
      return requested <= this.#length ? requested : this.#eof ? this.#length : 0;
    }

    #take(count) {
      if (this.#objectMode) {
        const {chunk, bytes, next} = this.#head;
        native(RELEASE, this.#token, READ_SIDE, bytes);
        this.#head = next;
        if (!next) this.#tail = null;
        this.#bytes -= bytes;
        this.#length--;
        this.#retireIfEmpty();
        return chunk;
      }
      const parts = [];
      let remaining = count, dropBytes = 0, consumed = 0, rest = null, next = null;
      for (let entry = this.#head; entry; entry = next) {
        next = entry.next;
        dropBytes += entry.bytes;
        consumed++;
        if (remaining < entry.length) {
          const string = typeof entry.chunk === 'string';
          const slice = string ? sliceText : sliceBuffer;
          const part = apply(slice, entry.chunk, [0, remaining]);
          const chunk = apply(slice, entry.chunk, [remaining]);
          const length = entry.length - remaining;
          rest = {chunk, length, bytes: string ? measureText(chunk, 'utf8') : length, next};
          apply(push, parts, [part]);
          break;
        }
        apply(push, parts, [entry.chunk]);
        remaining -= entry.length;
        if (!remaining) break;
      }
      const result = parts.length === 1 ? parts[0] :
        this.#encoding ? apply(join, parts, ['']) : apply(concatBuffers, undefined, [parts, count]);
      const restBytes = rest?.bytes ?? 0;
      // All slices and the result are ready. Publishing the new head needs no allocation.
      native(REPLACE, this.#token, READ_SIDE, restBytes, false, rest ? 1 : 0, dropBytes, consumed);
      this.#head = rest ?? next;
      if (!next) this.#tail = rest;
      this.#length -= count;
      this.#bytes -= dropBytes - restBytes;
      this.#retireIfEmpty();
      return result;
    }

    #scheduleReadable() {
      this.#needReadable = false;
      if (this.#readableScheduled) return;
      this.#readableScheduled = true;
      defer(() => this.#emitReadable());
    }

    #emitReadable() {
      if (this.#state.destroyed || this.#state.errored) return;
      if (this.#length || this.#eof) {
        this.emit('readable');
        this.#readableScheduled = false;
      }
      if (!this.#flowing && !this.#eof && this.#length <= this.#highWaterMark) this.#needReadable = true;
      this.#flow();
    }

    #scheduleRefill() {
      if (this.#refillScheduled || this.#reading || this.#state.constructing || this.#state.destroyed) return;
      this.#refillScheduled = true;
      defer(() => {
        try {
          while (!this.#reading && !this.#eof && !this.#state.destroyed && !this.#state.errored &&
              (this.#length < this.#highWaterMark || (this.#flowing && !this.#length))) {
            const before = this.#length;
            this.read(0);
            if (this.#length === before) break;
          }
        } finally { this.#refillScheduled = false; }
      });
    }

    #scheduleEnd() {
      if (this.#endScheduled || this.#ended || this.#state.destroyed) return;
      this.#endScheduled = true;
      defer(() => {
        this.#endScheduled = false;
        if (this.#length || this.#state.destroyed || this.#state.errored || this.#ended) return;
        this.#ended = true;
        this.#detachSignal();
        this.emit('end');
        if (this.#duplex) {
          if (this.allowHalfOpen === false && !this.writableEnded)
            defer(() => { if (!this.writableEnded && !this.#state.destroyed) this.end(); });
          this.#duplex.readEnded();
        } else if (this.#autoDestroy) this.destroy();
      });
    }

    isPaused() { return this.#paused === true || this.#flowing === false; }

    pause() {
      if (this.#flowing !== false) {
        this.#flowing = false;
        this.emit('pause');
      }
      this.#paused = true;
      return this;
    }

    resume() {
      if (!this.#flowing && !this.#state.destroyed) {
        this.#flowing = !this.#readableListening;
        if (!this.#resumeScheduled) {
          this.#resumeScheduled = true;
          defer(() => {
            if (!this.#reading && !this.#state.destroyed) this.read(0);
            this.#resumeScheduled = false;
            if (this.#state.destroyed) return;
            this.emit('resume');
            this.#flow();
            if (this.#flowing && !this.#reading && !this.#state.destroyed) this.read(0);
          });
        }
      }
      this.#paused = false;
      return this;
    }

    #flow() { while (this.#flowing && !this.#state.destroyed && this.read() !== null) {} }

    pipe(destination, options) {
      const end = options?.end !== false;
      const connection = {destination, listeners: [], waiting: false, active: true};
      const disconnect = () => this.#unpipeConnection(connection);
      const drain = () => {
        connection.waiting = false;
        this.#resumePipes();
      };
      const waitForDrain = () => {
        if (!connection.active) return;
        if (!connection.drainAttached) {
          subscribe(destination, 'on', 'drain', drain);
          connection.drainAttached = true;
        }
        connection.waiting = true;
        this.pause();
      };
      const forward = chunk => {
        if (!connection.active) return;
        try {
          if (destination.write(chunk) === false) waitForDrain();
        } catch (error) { destination.destroy(error); }
      };
      const onEnd = () => {
        if (!connection.active) return;
        if (end) destination.end();
        else disconnect();
      };
      const onError = error => {
        disconnect();
        if (!destination.listenerCount('error')) destination.emit('error', error);
      };
      const subscribe = (emitter, method, event, listener) => {
        emitter[method](event, listener);
        if (connection.active) apply(push, connection.listeners, [[emitter, event, listener]]);
        else emitter.removeListener(event, listener);
      };

      apply(push, this.#pipes, [connection]);
      try {
        if (this.#ended) defer(onEnd);
        else subscribe(this, 'once', 'end', onEnd);
        subscribe(destination, 'prependListener', 'error', onError);
        subscribe(destination, 'once', 'finish', disconnect);
        subscribe(destination, 'once', 'close', disconnect);
        const sourceClose = closeObservers(this);
        const destinationClose = closeObservers(destination);
        connection.clearObservers = () => {
          sourceClose.delete(disconnect);
          destinationClose?.delete(disconnect);
        };
        if (connection.active) {
          sourceClose.add(disconnect);
          destinationClose?.add(disconnect);
          subscribe(this, 'on', 'data', forward);
        }
        destination.emit('pipe', this);
        if (this.#state.closed || destination.closed) disconnect();
        else if (connection.active) {
          if (destination.writableNeedDrain === true) waitForDrain();
          else if (!this.#flowing) this.resume();
        }
      } catch (error) {
        try { this.#unpipeConnection(connection, false); }
        catch { /* Keep the registration error if a removal listener throws. */ }
        throw error;
      }
      return destination;
    }

    unpipe(destination) {
      if (destination) {
        const connection = this.#pipes.find(pipe => pipe.destination === destination);
        if (connection) this.#unpipeConnection(connection);
      } else {
        const pipes = this.#pipes;
        if (pipes.length) {
          this.#pipes = [];
          try { this.pause(); }
          finally {
            let error;
            for (const connection of pipes) {
              try { this.#unpipeConnection(connection); }
              catch (cause) { error ??= cause; }
            }
            if (error) throw error;
          }
        }
      }
      return this;
    }

    #unpipeConnection(connection, notify = true) {
      if (!connection.active) return;
      connection.active = false;
      const index = this.#pipes.indexOf(connection);
      if (index !== -1) apply(splice, this.#pipes, [index, 1]);
      connection.clearObservers?.();
      let error;
      for (const [emitter, event, listener] of connection.listeners) {
        try { emitter.removeListener(event, listener); }
        catch (cause) { error ??= cause; }
      }
      connection.listeners.length = 0;
      if (notify && index !== -1 && !this.#pipes.length) this.pause();
      else if (connection.waiting) this.#resumePipes();
      if (notify) connection.destination.emit('unpipe', this, {hasUnpiped: true});
      if (error) throw error;
    }

    #resumePipes() {
      if (this.#pipes.length && !this.#pipes.some(pipe => pipe.waiting) && this.listenerCount('data'))
        this.resume();
    }

    on(event, listener) {
      super.on(event, listener);
      this.#listen(event);
      return this;
    }

    once(event, listener) {
      super.once(event, listener);
      this.#listen(event);
      return this;
    }

    #listen(event) {
      if (this.#state.destroyed) return;
      if (event === 'data') {
        if (this.#flowing !== false) this.resume();
      } else if (event === 'readable' && !this.#ended && !this.#readableListening) {
        this.#readableListening = this.#needReadable = true;
        this.#flowing = false;
        this.#readableScheduled = false;
        if (this.#length) this.#scheduleReadable();
        else if (!this.#reading) defer(() => { if (!this.#state.destroyed) this.read(0); });
      }
    }

    removeListener(event, listener) {
      super.removeListener(event, listener);
      if (event === 'readable') this.#updateListening();
      return this;
    }

    removeAllListeners(...args) {
      super.removeAllListeners(...args);
      if (!args.length || args[0] === 'readable') this.#updateListening();
      return this;
    }

    #updateListening() {
      defer(() => {
        if (this.#state.destroyed) return;
        this.#readableListening = this.listenerCount('readable') > 0;
        if (this.#resumeScheduled && this.#paused === false) this.#flowing = true;
        else if (this.listenerCount('data') > 0) this.resume();
        else if (!this.#readableListening) this.#flowing = null;
      });
    }

    #construct() {
      let settled = false;
      const complete = error => defer(() => {
        if (settled) { this.#fail(error ?? multipleCallback()); return; }
        settled = true;
        this.#state.constructing = false;
        if (this.#state.destroyed) this.#startDestroy(this.#state.errored ?? error ?? null);
        else if (error) this.#fail(error, true);
        else this.#scheduleRefill();
      });
      try { this._construct(complete); }
      catch (error) { complete(error); }
    }

    #attachSignal(signal) {
      const onAbort = () => this.destroy(abortError(signal.reason));
      if (signal.aborted) onAbort();
      else {
        this.#signal = signal;
        this.#onAbort = onAbort;
        listen(signal, onAbort);
      }
    }

    #detachSignal() {
      if (!this.#signal) return;
      const signal = this.#signal;
      const onAbort = this.#onAbort;
      this.#signal = this.#onAbort = undefined;
      try { remove(signal, onAbort); }
      finally { rollback(signal, onAbort); }
    }

    #fail(error, deferEvent = false) {
      if (this.#duplex) { this.#duplex.fail(error, deferEvent); return; }
      if (this.#state.destroyed || this.#state.errored) return;
      this.#state.errored = error;
      if (this.#autoDestroy || this.#state.constructing) this.destroy(error);
      else if (deferEvent) defer(() => this.#emitError(error));
      else this.#emitError(error);
    }

    #emitError(error) {
      if (!error || this.#state.errorEmitted) return;
      this.#state.errorEmitted = true;
      this.emit('error', error);
    }

    destroy(error) {
      if (this.#state.destroyed) return this;
      this.#state.destroyed = true;
      if (error && !this.#state.errored) this.#state.errored = error;
      if (!this.#state.constructing) this.#startDestroy(error ?? null);
      return this;
    }

    #startDestroy(error) {
      let settled = false;
      const complete = reported => {
        if (settled) return;
        settled = this.#state.closed = true;
        if (reported && !this.#state.errored) this.#state.errored = reported;
        defer(() => {
          try {
            this.#detachSignal();
            this.#emitError(reported);
          } finally {
            this.#state.closeDelivered = true;
            this.#retireIfEmpty();
            notifyClose(this);
          }
          if (this.#emitClose) this.emit('close');
        });
      };
      try { this._destroy(error, complete); }
      catch (error) { if (settled) throw error; complete(error); }
    }

    #retireIfEmpty() {
      if (this.#duplex) { this.#duplex.retire(); return; }
      // Explicit reads of buffered data remain possible after close. Those
      // entries keep the stream owner live until consumed or collected.
      if (this.#state.closeDelivered && !this.#retired && !this.#head && !this.#pending.length) {
        native(RETIRE, this.#token);
        this.#retired = true;
      }
    }

    [Symbol.asyncIterator]() { return this.iterator(); }

    iterator(options) {
      if (options !== undefined && (options === null || typeof options !== 'object' || Array.isArray(options)))
        throw invalid('ERR_INVALID_ARG_TYPE', 'Invalid iterator options');
      const iterator = this.#iterate(options);
      iterator.stream = this;
      return iterator;
    }

    async *#iterate(options) {
      let wake = ignore, done = this.#ended, error = this.#state.errored;
      const closedAtStart = this.#state.closed;
      const readable = () => wake();
      const end = () => { done = true; wake(); };
      const failed = cause => { error ??= cause; wake(); };
      const close = () => {
        if (!this.#emitClose && !closedAtStart && !done && !error) return;
        if (!done && !error) error = failure('ERR_STREAM_PREMATURE_CLOSE', 'Premature close');
        wake();
      };
      const listeners = [['readable', readable], ['end', end], ['error', failed]];
      let attached = 0;
      try {
        for (const [event, listener] of listeners) {
          this.on(event, listener);
          attached++;
        }
        closeObservers(this).add(close);
        while (true) {
          const chunk = this.#state.destroyed ? null : this.read();
          if (chunk !== null) yield chunk;
          else if (error) throw error;
          else if (done) return;
          else if (this.#state.closeDelivered && (this.#emitClose || closedAtStart))
            throw failure('ERR_STREAM_PREMATURE_CLOSE', 'Premature close');
          else await new Promise(resolve => { wake = resolve; });
        }
      } finally {
        if (!done && !this.#state.destroyed && attached === listeners.length && options?.destroyOnReturn !== false &&
            (!error || this.#autoDestroy))
          this.destroy(error || abortError());
        const cleanup = () => {
          closeObservers(this).delete(close);
          for (let i = 0; i < attached; i++) this.removeListener(...listeners[i]);
        };
        if (this.#state.destroyed && !this.#state.closeDelivered) {
          // The iterator still owns its error listener while _destroy runs.
          closeObservers(this).delete(close);
          closeObservers(this).add(cleanup);
        } else cleanup();
      }
    }
  }

  function abortError(cause) {
    const error = !arguments.length ? new ErrorType('The operation was aborted') :
      new ErrorType('The operation was aborted', {cause});
    error.name = 'AbortError';
    error.code = 'ABORT_ERR';
    return error;
  }

  function Readable(options) {
    return construct(ReadableStream, [options], new.target ?? Readable);
  }

  class DuplexStream extends ReadableStream {
    constructor(options, duplex = {state: streamState()}) {
      super(options, duplex);
      try {
        this.allowHalfOpen = options?.allowHalfOpen !== false;
        // Initialize both sides on the same EventEmitter and native record.
        new Writable(options, streamConstruction, this, duplex);
      } catch (error) {
        native(RETIRE, duplex.token);
        throw error;
      }
    }
  }

  function Duplex(options) {
    return construct(DuplexStream, [options], new.target ?? Duplex);
  }

  class TransformStream extends DuplexStream {
    #duplex;
    #pendingWrite;

    constructor(options) {
      const duplex = {state: streamState(), transform: true};
      if ((options?.highWaterMark ?? options?.readableHighWaterMark) === 0)
        options = {...options, highWaterMark: null, readableHighWaterMark: 0,
          writableHighWaterMark: options.writableHighWaterMark || 0};
      super(options, duplex);
      this.#duplex = duplex;
      try {
        for (const name of ['transform', 'flush']) {
          const hook = options?.[name];
          if (typeof hook === 'function')
            defineProperty(this, '_' + name, {value: hook, writable: true, configurable: true, enumerable: true});
        }
        duplex.beforePrefinish = () => {
          if (this._final !== Transform.prototype._final) this.#finishTransform();
        };
        duplex.cancelWrite = () => {
          const done = this.#pendingWrite;
          this.#pendingWrite = undefined;
          if (done) defer(() => done(this.errored ?? destroyedError()));
        };
      } catch (error) {
        this.destroy();
        throw error;
      }
    }

    _transform(chunk, encoding, callback) {
      throw failure('ERR_METHOD_NOT_IMPLEMENTED', '_transform is not implemented');
    }

    _write(chunk, encoding, callback) {
      const before = this.readableLength;
      let settled = false;
      this._transform(chunk, encoding, (error, output) => {
        if (settled) { this.#duplex.fail(multipleCallback(), true); return; }
        settled = true;
        if (error || this.destroyed) { callback(error); return; }
        try { if (output != null) this.push(output); }
        catch (cause) {
          if (cause?.code !== 'ERR_QAPLET_LIMIT') throw cause;
          callback(cause);
          return;
        }
        if (this.#duplex.atEof()) defer(callback);
        else if (this.destroyed || this.writableEnded || before === this.readableLength ||
            this.readableLength < this.readableHighWaterMark) callback();
        else this.#pendingWrite = callback;
      });
    }

    _read() {
      const done = this.#pendingWrite;
      this.#pendingWrite = undefined;
      if (done) done();
    }

    _final(callback) { this.#finishTransform(callback); }

    #finishTransform(callback) {
      const complete = (error, output) => {
        if (!error && !this.destroyed) {
          try {
            if (output != null) this.push(output);
            this.push(null);
          } catch (cause) {
            if (cause?.code !== 'ERR_QAPLET_LIMIT') throw cause;
            error = cause;
          }
        }
        if (callback) callback(error);
        else if (error) this.destroy(error);
      };
      if (typeof this._flush !== 'function' || this.destroyed) { complete(); return; }
      this.#duplex.flushing = true;
      let settled = false;
      const done = (error, output) => {
        if (settled) { this.#duplex.fail(multipleCallback(), true); return; }
        settled = true;
        this.#duplex.flushing = false;
        try { complete(error, output); }
        finally { this.#duplex.retire(); }
      };
      try { this._flush(done); }
      catch (error) { if (settled) throw error; done(error); }
    }
  }

  function Transform(options) {
    return construct(TransformStream, [options], new.target ?? Transform);
  }

  class PassThroughStream extends TransformStream {
    _transform(chunk, encoding, callback) { callback(null, chunk); }
  }

  function PassThrough(options) {
    return construct(PassThroughStream, [options], new.target ?? PassThrough);
  }

  setPrototypeOf(PassThrough, Transform);
  PassThrough.prototype = PassThroughStream.prototype;
  PassThrough.prototype.constructor = PassThrough;
  setPrototypeOf(Transform, Duplex);
  Transform.prototype = TransformStream.prototype;
  Transform.prototype.constructor = Transform;
  setPrototypeOf(Duplex, Readable);
  Duplex.prototype = DuplexStream.prototype;
  Duplex.prototype.constructor = Duplex;
  for (const name of ['write', 'end', 'destroy', 'setDefaultEncoding', '_write',
    'writable', 'writableLength', 'writableHighWaterMark', 'writableObjectMode',
    'writableNeedDrain', 'writableEnded', 'writableFinished']) {
    defineProperty(Duplex.prototype, name, getOwnPropertyDescriptor(Writable.prototype, name));
  }

  setPrototypeOf(Readable, Stream);
  Readable.prototype = ReadableStream.prototype;
  Readable.prototype.constructor = Readable;
  defineProperty(Readable.prototype, 'addListener', {value: Readable.prototype.on, writable: true, configurable: true});
  defineProperty(Readable.prototype, 'off', {value: Readable.prototype.removeListener, writable: true, configurable: true});
  defineProperty(Stream, 'Stream', {value: Stream, writable: true, configurable: true, enumerable: true});
  defineProperty(Stream, 'Writable', {value: Writable, writable: true, configurable: true, enumerable: true});
  defineProperty(Stream, 'Readable', {value: Readable, writable: true, configurable: true, enumerable: true});
  defineProperty(Stream, 'Duplex', {value: Duplex, writable: true, configurable: true, enumerable: true});
  defineProperty(Stream, 'Transform', {value: Transform, writable: true, configurable: true, enumerable: true});
  defineProperty(Stream, 'PassThrough', {value: PassThrough, writable: true, configurable: true, enumerable: true});

  const then = Promise.prototype.then;
  const minimum = Math.min;
  const processTerminal = Symbol();

  class StandardInput extends Readable {
    #endpoint;

    constructor(options, endpoint) {
      super(options);
      this.#endpoint = endpoint;
    }

    pause() { this.#endpoint()?.unref(); return super.pause(); }
    resume() { this.#endpoint()?.ref(); return super.resume(); }
  }

  class ReadStream extends StandardInput {
    #endpoint;

    constructor(key, options, endpoint) {
      if (key !== processTerminal)
        throw failure('ERR_QAPLET_UNSUPPORTED', 'Independent terminal construction is unsupported');
      super(options, endpoint);
      this.#endpoint = endpoint;
    }

    get isTTY() { return true; }
    get isRaw() { return this.#endpoint().raw(); }

    setRawMode(mode) {
      if (mode === 'io') throw failure('ERR_QAPLET_UNSUPPORTED', 'Raw IO mode is unsupported');
      if (mode !== 'raw' && typeof mode !== 'boolean')
        throw invalid('ERR_INVALID_ARG_TYPE', 'Expected a boolean or raw mode');
      this.#endpoint().raw(mode === 'raw' || mode);
      return this;
    }
  }

  let observeTerminalSize;
  class WriteStream extends Writable {
    #columns;
    #rows;

    static {
      observeTerminalSize = (stream, endpoint) => {
        const size = endpoint.observeResize(result => {
          if (stream.destroyed) return;
          if (result instanceof ErrorType) { stream.emit('error', result); return; }
          if (result.columns === stream.#columns && result.rows === stream.#rows) return;
          stream.#columns = result.columns;
          stream.#rows = result.rows;
          stream.emit('resize');
        });
        stream.#columns = size?.columns;
        stream.#rows = size?.rows;
      };
    }

    constructor(key, options, prepareWrite) {
      if (key !== processTerminal)
        throw failure('ERR_QAPLET_UNSUPPORTED', 'Independent terminal construction is unsupported');
      super(options, standardOutput, undefined, undefined, prepareWrite);
    }

    get isTTY() { return true; }
    get columns() { return this.#columns; }
    get rows() { return this.#rows; }
    getWindowSize() { return [this.#columns, this.#rows]; }
  }

  function nodeStdio(stream, open, terminal) {
    let endpoint;
    const getEndpoint = () => endpoint;
    const settle = (task, done, failed) => apply(then, task.promise, [
      result => defer(() => done(result)), error => defer(() => failed(error))
    ]);
    const destroy = (error, done) => {
      if (!endpoint) { done(error); return; }
      endpoint.ref();
      endpoint.close();
      apply(then, endpoint.closed, [() => defer(() => done(error))]);
    };
    const input = {
      __proto__: null,
      highWaterMark: terminal ? 0 : minimum(byteHighWaterMark, ioBlock),
      read(size) {
        if (!endpoint) { this.push(null); return; }
        try {
          endpoint.ref();
          settle(endpoint.read(minimum(size || 1, ioBlock)), ({bytes, eof}) => {
            if (this.destroyed) return;
            if (viewBytes(bytes)) this.push(bytes);
            if (eof) this.push(null);
          }, error => this.destroy(error));
        } catch (error) { this.destroy(error); }
      },
      destroy
    };
    const prepareWrite = (chunk, bytes) => {
      if (!endpoint || !bytes) return null;
      const operation = endpoint.prepare(chunk);
      // Queued calls can be cancelled before their write hook is selected.
      // Keep the rejection observed even when there is no active JS hook.
      apply(then, operation.promise, [undefined, ignore]);
      return operation;
    };
    const output = {__proto__: null, destroy};
    const value = stream === 0 ?
      (terminal ? new ReadStream(processTerminal, input, getEndpoint) : new StandardInput(input, getEndpoint)) :
      (terminal ? new WriteStream(processTerminal, output, prepareWrite) :
        new Writable(output, standardOutput, undefined, undefined, prepareWrite));
    endpoint = open && open();
    if (terminal && stream !== 0) observeTerminalSize(value, endpoint);
    return value;
  }
  const isatty = installStdio(nodeStdio);
  return {Stream, tty: {isatty, ReadStream, WriteStream}};
})
