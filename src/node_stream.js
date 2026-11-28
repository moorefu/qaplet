/* SPDX-License-Identifier: MIT */
(function (EventEmitter, buffer, abort, defer, native, byteHighWaterMark) {
  'use strict';

  const {apply} = Reflect;
  const {assign, defineProperty} = Object;
  const {push, shift, splice} = Array.prototype;
  const isView = ArrayBuffer.isView;
  const isInteger = Number.isInteger;
  const lower = String.prototype.toLowerCase;
  const {isEncoding, measureText, fromText, viewBytes, asBuffer} = buffer;
  const {listen, remove, rollback} = abort;
  const ErrorType = Error, TypeErrorType = TypeError;
  const ignore = () => {};

  const CREATE = 0, CHECK = 1, ACCEPT = 2, RELEASE = 3, RETIRE = 4;
  const invalid = (code, message) => assign(new TypeErrorType(message), {code});
  const failure = (code, message) => assign(new ErrorType(message), {code});
  const destroyedError = () => failure('ERR_STREAM_DESTROYED', 'Stream is destroyed');
  const multipleCallback = () => failure('ERR_MULTIPLE_CALLBACK', 'Callback called multiple times');

  const writableConstruction = Symbol();

  class Stream extends EventEmitter {
    #record;

    constructor(key, record = undefined) {
      const token = key === writableConstruction ? record : native(CREATE);
      super();
      this.#record = token;
    }
  }

  class Writable extends Stream {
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

    constructor(options) {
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
      super(writableConstruction, token);
      this.#token = token;
      try {
        this.#objectMode = objectMode;
        this.#highWaterMark = highWaterMark;
        this.#defaultEncoding = defaultEncoding;
        this.#decodeStrings = options?.decodeStrings !== false;
        this.#autoDestroy = options?.autoDestroy !== false;
        this.#emitClose = options?.emitClose !== false;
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
          const vector = this.#queue.length > 1 && typeof this._writev === 'function';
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
          const {chunk, encoding} = entries[0];
          this._write(chunk, encoding, done);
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

  defineProperty(Stream, 'Stream', {value: Stream, writable: true, configurable: true, enumerable: true});
  defineProperty(Stream, 'Writable', {value: Writable, writable: true, configurable: true, enumerable: true});
  return Stream;
})
