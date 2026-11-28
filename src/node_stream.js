/* SPDX-License-Identifier: MIT */
(function (EventEmitter, buffer, abort, defer, native, byteHighWaterMark, installStdio, ioBlock) {
  'use strict';

  const {apply, construct} = Reflect;
  const {assign, defineProperty, setPrototypeOf} = Object;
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

  class Stream extends EventEmitter {
    #record;

    constructor(key, record = undefined) {
      const token = key === streamConstruction ? record : native(CREATE);
      super();
      this.#record = token;
    }
  }

  class Writable extends Stream {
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
    #constructing = false;
    #ending = false;
    #finalizing = false;
    #prefinished = false;
    #finished = false;
    #finishScheduled = false;
    #destroyed = false;
    #closed = false;
    #closeDelivered = false;
    #errored = null;
    #errorEmitted = false;
    #needDrain = false;
    #pendingCallbacks = 0;
    #syncWrites = [];
    #endCallbacks = [];

    constructor(options, key = undefined, prepareWrite = undefined) {
      const objectMode = !!options?.objectMode;
      const highWaterMark = options?.highWaterMark ?? (objectMode ? 16 : byteHighWaterMark);
      if (!isInteger(highWaterMark) || highWaterMark < 0)
        throw invalid('ERR_INVALID_ARG_VALUE', 'Invalid highWaterMark');
      const defaultEncoding = options?.defaultEncoding || 'utf8';
      if (!isEncoding(defaultEncoding))
        throw invalid('ERR_UNKNOWN_ENCODING', 'Unknown default encoding');
      const signal = options?.signal;
      if (signal !== undefined && (signal === null || typeof signal !== 'object' || !('aborted' in signal)))
        throw invalid('ERR_INVALID_ARG_TYPE', 'Invalid signal');

      const token = native(CREATE);
      super(streamConstruction, token);
      this.#token = token;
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
        this.#constructing = typeof this._construct === 'function';
        if (signal !== undefined) this.#attachSignal(signal);
        if (this.#constructing) defer(() => this.#construct());
      } catch (error) {
        if (this.#signal) rollback(this.#signal, this.#onAbort);
        native(RETIRE, token);
        throw error;
      }
    }

    get writable() { return !this.#ending && !this.#destroyed && !this.#errored; }
    get writableLength() { return this.#length; }
    get writableHighWaterMark() { return this.#highWaterMark; }
    get writableObjectMode() { return this.#objectMode; }
    get writableNeedDrain() { return !this.#destroyed && !this.#ending && this.#needDrain; }
    get writableEnded() { return this.#ending; }
    get writableFinished() { return this.#finished; }
    get destroyed() { return this.#destroyed; }
    get closed() { return this.#closed; }
    get errored() { return this.#errored; }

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
        if (!this.#destroyed) this.#fail(error, true);
        return false;
      }
      if (this.#errored) {
        defer(() => callback(this.#errored));
        return false;
      }
      this.#accept(entry);
      const ready = this.#length === 0 || this.#length < this.#highWaterMark;
      if (!ready) this.#needDrain = true;
      return ready && !this.#destroyed && !this.#errored;
    }

    end(chunk, encoding, callback) {
      if (typeof chunk === 'function') { callback = chunk; chunk = undefined; }
      else if (typeof encoding === 'function') { callback = encoding; encoding = null; }
      let error = null;
      if (chunk != null) {
        const entry = this.#describe(chunk, encoding, ignore);
        error = this.#writeError();
        if (error) {
          if (!this.#destroyed) this.#fail(error, true);
        } else if (!this.#errored) this.#accept(entry);
      }
      if (!error && !this.#ending && !this.#destroyed && !this.#errored) {
        this.#ending = true;
        this.#maybeFinish();
      } else if (!error && this.#finished) {
        error = failure('ERR_STREAM_ALREADY_FINISHED', 'Stream is already finished');
      }
      if (typeof callback === 'function') {
        error ??= this.#errored;
        if (!error && this.#destroyed && !this.#active) error = destroyedError();
        if (error) defer(() => callback(error));
        else apply(push, this.#endCallbacks, [callback]);
      }
      return this;
    }

    #writeError() {
      if (this.#ending) return failure('ERR_STREAM_WRITE_AFTER_END', 'Write after end');
      if (this.#destroyed) return destroyedError();
      return null;
    }

    destroy(error) {
      if (this.#destroyed) return this;
      this.#destroyed = true;
      if (error && !this.#errored) this.#errored = error;
      if (!this.#constructing) this.#startDestroy(error ?? null);
      return this;
    }

    #attachSignal(signal) {
      const onAbort = () => {
        const error = new ErrorType('The operation was aborted', {cause: signal.reason});
        error.name = 'AbortError';
        error.code = 'ABORT_ERR';
        this.destroy(error);
      };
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
      native(CHECK, this.#token, entry.bytes, this.#objectMode);
      if (entry.decode) {
        entry.chunk = fromText(entry.chunk, entry.encoding);
        entry.encoding = 'buffer';
      } else if (entry.view) entry.chunk = asBuffer(entry.chunk);
      if (this.#prepareWrite) entry.operation = this.#prepareWrite(entry.chunk, entry.bytes);
      native(ACCEPT, this.#token, entry.bytes, this.#objectMode);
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
        this.#constructing = false;
        if (this.#destroyed) this.#startDestroy(this.#errored ?? error ?? null);
        else if (error) this.#fail(error, true);
        else {
          this.#flush();
          this.#maybeFinish();
        }
      });
      try { this._construct(complete); }
      catch (error) { complete(error); }
    }

    #flush() {
      if (this.#constructing || this.#flushing || this.#destroyed || this.#errored) return;
      this.#flushing = true;
      try {
        while (!this.#active && !this.#destroyed && !this.#errored && this.#queue.length) {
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
        if (error && !this.#errored) this.#errored = error;
        const callbacks = [];
        for (const entry of batch) {
          this.#length -= entry.length;
          native(RELEASE, this.#token, entry.bytes);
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
      if (!error && !this.#ending && !this.#destroyed && !this.#errored && !this.#length && this.#needDrain) {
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
      if (error && !this.#destroyed) {
        if (!synchronous) this.#finishCallbacks(this.#errored);
        this.#fail(this.#errored);
      }
      if (this.#destroyed) this.#abandonQueued();
      else this.#maybeFinish();
    }

    #maybeFinish() {
      if (!this.#ending || this.#errored || this.#destroyed || this.#constructing ||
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
            if (this.#destroyed) { this.#retireIfClosed(); return; }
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
      this.emit('prefinish');
      this.#scheduleFinish();
    }

    #scheduleFinish() {
      if (this.#finishScheduled || !this.#prefinished || this.#pendingCallbacks) return;
      this.#finishScheduled = true;
      defer(() => {
        if (this.#destroyed || this.#errored) return;
        this.#finished = true;
        this.#detachSignal();
        this.#finishCallbacks(null);
        this.emit('finish');
        if (this.#autoDestroy) this.destroy();
      });
    }

    #finishCallbacks(error) {
      const callbacks = this.#endCallbacks;
      this.#endCallbacks = [];
      for (const callback of callbacks) callback(error);
    }

    #fail(error, deferEvent = false) {
      if (this.#destroyed) return;
      if (!this.#errored) this.#errored = error;
      if (this.#autoDestroy || this.#constructing) this.destroy(this.#errored);
      else {
        const deliver = () => {
          this.#abandonQueued();
          this.#emitError(this.#errored);
        };
        if (deferEvent) defer(deliver);
        else deliver();
      }
    }

    #emitError(error) {
      if (!error || this.#errorEmitted) return;
      this.#errorEmitted = true;
      this.emit('error', error);
    }

    #startDestroy(error) {
      let settled = false;
      const complete = destroyError => {
        if (settled) return;
        settled = true;
        this.#closed = true;
        const reported = destroyError;
        if (!this.#errored && reported) this.#errored = reported;
        defer(() => {
          try {
            this.#detachSignal();
            this.#abandonQueued();
            this.#emitError(reported);
            if (this.#emitClose) this.emit('close');
          } finally {
            this.#closeDelivered = true;
            this.#retireIfClosed();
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
      const error = this.#errored ?? destroyedError();
      for (const entry of queue) {
        this.#length -= entry.length;
        this.#pendingCallbacks--;
        native(RELEASE, this.#token, entry.bytes);
        entry.chunk = undefined;
      }
      this.#retireIfClosed();
      for (const entry of queue) entry.callback(error);
      this.#finishCallbacks(error);
    }

    #retireIfClosed() {
      if (this.#closeDelivered && !this.#constructing && !this.#finalizing && !this.#active && !this.#queue.length)
        native(RETIRE, this.#token);
    }
  }

  class ReadableStream extends Stream {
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
    #constructing = false;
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
    #destroyed = false;
    #closed = false;
    #closeDelivered = false;
    #retired = false;
    #closeObservers = new Set();
    #errored = null;
    #errorEmitted = false;

    constructor(options) {
      const objectMode = !!options?.objectMode;
      const highWaterMark = options?.highWaterMark ?? (objectMode ? 16 : byteHighWaterMark);
      if (!isInteger(highWaterMark) || highWaterMark < 0)
        throw invalid('ERR_INVALID_ARG_VALUE', 'Invalid highWaterMark');
      const encoding = options?.encoding || null;
      const decoderName = encoding === null ? null : canonicalEncoding(encoding);
      const signal = options?.signal;
      if (signal !== undefined && (signal === null || typeof signal !== 'object' || !('aborted' in signal)))
        throw invalid('ERR_INVALID_ARG_TYPE', 'Invalid signal');
      const token = native(CREATE);
      super(streamConstruction, token);
      this.#token = token;
      try {
        this.#objectMode = objectMode;
        this.#highWaterMark = highWaterMark;
        this.#encoding = encoding;
        this.#decoderName = decoderName;
        this.#defaultEncoding = options?.defaultEncoding || 'utf8';
        this.#autoDestroy = options?.autoDestroy !== false;
        this.#emitClose = options?.emitClose !== false;
        for (const name of ['construct', 'read', 'destroy']) {
          const hook = options?.[name];
          if (typeof hook === 'function')
            defineProperty(this, '_' + name, {value: hook, writable: true, configurable: true, enumerable: true});
        }
        this.#constructing = typeof this._construct === 'function';
        if (signal !== undefined) this.#attachSignal(signal);
        if (this.#constructing) defer(() => this.#construct());
      } catch (error) {
        if (this.#signal) rollback(this.#signal, this.#onAbort);
        native(RETIRE, token);
        throw error;
      }
    }

    get readable() { return !this.#destroyed && !this.#errored && !this.#ended; }
    get readableLength() { return this.#length; }
    get readableHighWaterMark() { return this.#highWaterMark; }
    get readableObjectMode() { return this.#objectMode; }
    get readableEncoding() { return this.#encoding; }
    get readableFlowing() { return this.#flowing; }
    get readableEnded() { return this.#ended; }
    get destroyed() { return this.#destroyed; }
    get closed() { return this.#closed; }
    get errored() { return this.#errored; }

    _read() { throw failure('ERR_METHOD_NOT_IMPLEMENTED', '_read is not implemented'); }
    _destroy(error, callback) { callback(error); }

    push(chunk, encoding) {
      if (chunk === null) {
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
      if (this.#destroyed || this.#errored) return false;

      const direct = this.#flowing === true && !this.#synchronous && !this.#length && this.listenerCount('data') > 0;
      let entry;
      if (!this.#objectMode && !text) {
        // Decode work has the per-Buffer input bound. Only its output and
        // pending bytes compete with retained queue data.
        if (this.#decoderName) checkInputSize(bytes);
        else native(CHECK, this.#token, bytes, false);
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
      native(direct ? CHECK : ACCEPT, this.#token, bytes, this.#objectMode);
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
      if (direct && entry) native(CHECK, this.#token, bytes + pending.length, this.#objectMode,
        1 + !!pending.length, oldBytes, oldItems);
      native(REPLACE, this.#token, (direct ? 0 : bytes) + pending.length, this.#objectMode,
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
      }
      const bytes = measureText(content, 'utf8');
      const oldPending = this.#pending.length;
      const length = this.#objectMode ? +!!content : content.length;
      const entry = length ? {chunk: content, length, bytes, next: null} : null;
      if (!this.#retired) native(REPLACE, this.#token, bytes + pending.length, this.#objectMode,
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
      if (!this.#reading && !this.#constructing && !this.#eof && !this.#destroyed && !this.#errored &&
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
      if (result !== null && !this.#errorEmitted && !this.#closeDelivered) this.emit('data', result);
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
        native(RELEASE, this.#token, bytes);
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
      native(REPLACE, this.#token, restBytes, false, rest ? 1 : 0, dropBytes, consumed);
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
      if (this.#destroyed || this.#errored) return;
      if (this.#length || this.#eof) {
        this.emit('readable');
        this.#readableScheduled = false;
      }
      if (!this.#flowing && !this.#eof && this.#length <= this.#highWaterMark) this.#needReadable = true;
      this.#flow();
    }

    #scheduleRefill() {
      if (this.#refillScheduled || this.#reading || this.#constructing || this.#destroyed) return;
      this.#refillScheduled = true;
      defer(() => {
        try {
          while (!this.#reading && !this.#eof && !this.#destroyed && !this.#errored &&
              (this.#length < this.#highWaterMark || (this.#flowing && !this.#length))) {
            const before = this.#length;
            this.read(0);
            if (this.#length === before) break;
          }
        } finally { this.#refillScheduled = false; }
      });
    }

    #scheduleEnd() {
      if (this.#endScheduled || this.#ended || this.#destroyed) return;
      this.#endScheduled = true;
      defer(() => {
        this.#endScheduled = false;
        if (this.#length || this.#destroyed || this.#errored || this.#ended) return;
        this.#ended = true;
        this.#detachSignal();
        this.emit('end');
        if (this.#autoDestroy) this.destroy();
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
      if (!this.#flowing && !this.#destroyed) {
        this.#flowing = !this.#readableListening;
        if (!this.#resumeScheduled) {
          this.#resumeScheduled = true;
          defer(() => {
            if (!this.#reading && !this.#destroyed) this.read(0);
            this.#resumeScheduled = false;
            if (this.#destroyed) return;
            this.emit('resume');
            this.#flow();
            if (this.#flowing && !this.#reading && !this.#destroyed) this.read(0);
          });
        }
      }
      this.#paused = false;
      return this;
    }

    #flow() { while (this.#flowing && !this.#destroyed && this.read() !== null) {} }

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
      if (this.#destroyed) return;
      if (event === 'data') {
        if (this.#flowing !== false) this.resume();
      } else if (event === 'readable' && !this.#ended && !this.#readableListening) {
        this.#readableListening = this.#needReadable = true;
        this.#flowing = false;
        this.#readableScheduled = false;
        if (this.#length) this.#scheduleReadable();
        else if (!this.#reading) defer(() => { if (!this.#destroyed) this.read(0); });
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
        if (this.#destroyed) return;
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
        this.#constructing = false;
        if (this.#destroyed) this.#startDestroy(this.#errored ?? error ?? null);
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
      if (this.#destroyed || this.#errored) return;
      this.#errored = error;
      if (this.#autoDestroy || this.#constructing) this.destroy(error);
      else if (deferEvent) defer(() => this.#emitError(error));
      else this.#emitError(error);
    }

    #emitError(error) {
      if (!error || this.#errorEmitted) return;
      this.#errorEmitted = true;
      this.emit('error', error);
    }

    destroy(error) {
      if (this.#destroyed) return this;
      this.#destroyed = true;
      if (error && !this.#errored) this.#errored = error;
      if (!this.#constructing) this.#startDestroy(error ?? null);
      return this;
    }

    #startDestroy(error) {
      let settled = false;
      const complete = reported => {
        if (settled) return;
        settled = this.#closed = true;
        if (reported && !this.#errored) this.#errored = reported;
        defer(() => {
          try {
            this.#detachSignal();
            this.#emitError(reported);
          } finally {
            this.#closeDelivered = true;
            this.#retireIfEmpty();
            for (const observer of this.#closeObservers) observer();
            this.#closeObservers.clear();
          }
          if (this.#emitClose) this.emit('close');
        });
      };
      try { this._destroy(error, complete); }
      catch (error) { if (settled) throw error; complete(error); }
    }

    #retireIfEmpty() {
      // Explicit reads of buffered data remain possible after close. Those
      // entries keep the stream owner live until consumed or collected.
      if (this.#closeDelivered && !this.#retired && !this.#head && !this.#pending.length) {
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
      let wake = ignore, done = this.#ended, error = this.#errored;
      const closedAtStart = this.#closed;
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
        this.#closeObservers.add(close);
        while (true) {
          const chunk = this.#destroyed ? null : this.read();
          if (chunk !== null) yield chunk;
          else if (error) throw error;
          else if (done) return;
          else if (this.#closeDelivered && (this.#emitClose || closedAtStart))
            throw failure('ERR_STREAM_PREMATURE_CLOSE', 'Premature close');
          else await new Promise(resolve => { wake = resolve; });
        }
      } finally {
        if (!done && !this.#destroyed && attached === listeners.length && options?.destroyOnReturn !== false &&
            (!error || this.#autoDestroy))
          this.destroy(error || abortError());
        const cleanup = () => {
          this.#closeObservers.delete(close);
          for (let i = 0; i < attached; i++) this.removeListener(...listeners[i]);
        };
        if (this.#destroyed && !this.#closeDelivered) {
          // The iterator still owns its error listener while _destroy runs.
          this.#closeObservers.delete(close);
          this.#closeObservers.add(cleanup);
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

  setPrototypeOf(Readable, Stream);
  Readable.prototype = ReadableStream.prototype;
  Readable.prototype.constructor = Readable;
  defineProperty(Readable.prototype, 'addListener', {value: Readable.prototype.on, writable: true, configurable: true});
  defineProperty(Readable.prototype, 'off', {value: Readable.prototype.removeListener, writable: true, configurable: true});
  defineProperty(Stream, 'Stream', {value: Stream, writable: true, configurable: true, enumerable: true});
  defineProperty(Stream, 'Writable', {value: Writable, writable: true, configurable: true, enumerable: true});
  defineProperty(Stream, 'Readable', {value: Readable, writable: true, configurable: true, enumerable: true});

  const then = Promise.prototype.then;
  const minimum = Math.min;
  function nodeStdio(stream, open, terminal) {
    let endpoint;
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
      highWaterMark: minimum(byteHighWaterMark, ioBlock),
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
    class StandardInput extends Readable {
      pause() { endpoint?.unref(); return super.pause(); }
      resume() { endpoint?.ref(); return super.resume(); }
    }
    const prepareWrite = (chunk, bytes) => {
      if (!endpoint || !bytes) return null;
      const operation = endpoint.prepare(chunk);
      // Queued calls can be cancelled before their write hook is selected.
      // Keep the rejection observed even when there is no active JS hook.
      apply(then, operation.promise, [undefined, ignore]);
      return operation;
    };
    const value = stream === 0 ? new StandardInput(input) : new Writable({__proto__: null, destroy}, standardOutput, prepareWrite);
    endpoint = open && open();
    if (terminal) defineProperty(value, 'isTTY', {value: true, enumerable: true});
    return value;
  }
  installStdio(nodeStdio);
  return Stream;
})
