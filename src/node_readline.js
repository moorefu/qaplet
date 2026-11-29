/* SPDX-License-Identifier: MIT */
(function (EventEmitter, buffer, abort, defer, limit, unsupported, lineLimit, historyItems, historyBytes) {
  'use strict';

  const {apply, construct} = Reflect;
  const {assign, setPrototypeOf} = Object;
  const {charCodeAt, slice} = String.prototype;
  const {measureText, decodeUtf8Chunk} = buffer;
  const {isView} = ArrayBuffer;
  const {isArray} = Array;
  const sliceArray = Array.prototype.slice;
  const {isFinite, isInteger} = Number;
  const {max} = Math;
  const {now} = Date;
  const {listen, remove, rollback} = abort;
  const SignalSet = Set;
  const {add: setAdd, delete: setDelete, forEach: setEach} = Set.prototype;
  const ErrorType = Error, TypeErrorType = TypeError, RangeErrorType = RangeError, PromiseType = Promise;
  const invalid = (code, message) => assign(new TypeErrorType(message), {code});
  const outOfRange = name => assign(new RangeErrorType('Invalid ' + name), {code: 'ERR_OUT_OF_RANGE'});
  const afterClose = () => assign(new ErrorType('Readline was closed'), {code: 'ERR_USE_AFTER_CLOSE'});
  const ignore = () => {};
  const rethrow = error => { throw error; };
  const aborted = signal => assign(new ErrorType('The operation was aborted', {cause: signal.reason}),
    {name: 'AbortError', code: 'ABORT_ERR'});

  function checkSignal(signal) {
    if (typeof signal !== 'object' || !('aborted' in signal))
      throw invalid('ERR_INVALID_ARG_TYPE', 'Expected an AbortSignal');
  }

  function visitParts(text, start, visit) {
    for (let index = start; index < text.length; index++) {
      const code = apply(charCodeAt, text, [index]);
      if (code !== 10 && code !== 13 && code !== 0x2028 && code !== 0x2029) continue;
      const terminalCR = code === 13 && index + 1 === text.length;
      if (visit(start, index, true, terminalCR) === false) return;
      if (code === 13 && apply(charCodeAt, text, [index + 1]) === 10) index++;
      start = index + 1;
    }
    visit(start, text.length, false, false);
  }

  class LineInterface extends EventEmitter {
    #source;
    #pendingUtf8;
    #lineState = {__proto__: null, tail: '', bytes: 0, returnAt: undefined};
    #prompt = '> ';
    #question;
    #subscriptions = new SignalSet();
    #closing = false;
    #history = [];
    #historySize = 30;
    #onData = chunk => {
      if (this.closed || chunk === undefined) return;
      const {text, pending} = this.#decodeInput(chunk);
      this.#pendingUtf8 = pending;
      this.#consumeText(text, this.#inputStart(text), this.#lineState, line => {
        this.#emitLine(line);
        return !this.closed;
      }, error => {
        const question = this.#takeQuestion();
        try {
          if (question?.reject) question.reject(error);
          else this.emit('error', error);
        }
        finally { this.close(); }
      });
    };
    #onError = error => {
      if (!this.closed) this.emit('error', error);
    };
    #onClose = () => this.close();
    #onEnd = () => {
      if (this.closed) return;
      const tail = this.#takeLine();
      try { if (tail.length) this.emit('line', tail); }
      finally { this.close(); }
    };

    constructor(input, output, completer, terminal) {
      super();
      let delay, prompt, signal, tabSize, escapeCodeTimeout, history, historySize;
      if (input?.input) {
        ({output, completer, terminal, crlfDelay: delay, prompt, signal,
          tabSize, escapeCodeTimeout, history, historySize} = input);
        input = input.input;
      }
      if (tabSize !== undefined) {
        if (typeof tabSize !== 'number') throw invalid('ERR_INVALID_ARG_TYPE', 'Invalid tabSize');
        if (!isInteger(tabSize) || tabSize < 1 || tabSize > 4294967295) throw outOfRange('tabSize');
      }
      if (escapeCodeTimeout !== undefined && !isFinite(escapeCodeTimeout))
        throw invalid('ERR_INVALID_ARG_VALUE', 'Invalid escapeCodeTimeout');
      if (historySize !== undefined) this.historySize = historySize;
      if (history !== undefined) this.history = history;
      if (completer !== undefined && typeof completer !== 'function')
        throw invalid('ERR_INVALID_ARG_VALUE', 'Invalid completer');
      if (terminal === undefined) terminal = output?.isTTY;
      if (terminal) unsupported();
      if (typeof input?.on !== 'function' || typeof input?.resume !== 'function' ||
          typeof input?.pause !== 'function' || typeof input?.removeListener !== 'function')
        throw invalid('ERR_INVALID_ARG_TYPE', 'Expected a readable input stream');
      this.#source = this.input = input;
      this.output = output;
      this.completer = completer;
      this.terminal = false;
      this.line = '';
      this.tabSize = tabSize ?? 8;
      this.escapeCodeTimeout = escapeCodeTimeout ?? 500;
      if (prompt !== undefined) this.setPrompt(prompt);
      if (signal) checkSignal(signal);
      this.crlfDelay = delay ? max(100, delay) : 100;
      try {
        const preaborted = signal && signal.aborted;
        input.on('error', this.#onError);
        input.on('close', this.#onClose);
        input.on('end', this.#onEnd);
        if (signal && !preaborted) this.#subscribe(signal, () => this.close());
        input.on('data', this.#onData);
        input.resume();
        if (preaborted) defer(() => this.close());
      } catch (error) {
        try { this.#detachInput(); } catch {}
        try { this.#detachSignals(); } catch {}
        throw error;
      }
    }

    #detachInput() {
      let failure;
      for (const [event, listener] of [
        ['error', this.#onError], ['data', this.#onData], ['end', this.#onEnd], ['close', this.#onClose]
      ]) {
        try { this.#source.removeListener(event, listener); }
        catch (error) { failure ??= error; }
      }
      if (failure) throw failure;
    }

    get history() { return apply(sliceArray, this.#history, []); }

    set history(entries) {
      if (!isArray(entries)) throw invalid('ERR_INVALID_ARG_TYPE', 'Expected a history array');
      const length = entries.length;
      if (length > historyItems) limit();
      const history = [];
      let bytes = 0;
      for (let index = 0; index < length; index++) {
        const line = entries[index];
        if (typeof line !== 'string') throw invalid('ERR_INVALID_ARG_TYPE', 'Expected history text');
        if (line.length > historyBytes - bytes) limit();
        bytes += measureText(line, 'utf8');
        if (bytes > historyBytes) limit();
        history[index] = line;
      }
      this.#history = history;
    }

    get historySize() { return this.#historySize; }

    set historySize(size) {
      if (typeof size !== 'number') throw invalid('ERR_INVALID_ARG_TYPE', 'Invalid historySize');
      if (!(size >= 0)) throw outOfRange('historySize');
      this.#historySize = size;
    }

    #subscribe(signal, action) {
      const subscription = {
        signal,
        listener: () => {
          this.#unsubscribe(subscription);
          if (!this.closed) action();
        }
      };
      apply(setAdd, this.#subscriptions, [subscription]);
      try { listen(signal, subscription.listener); }
      catch (error) {
        apply(setDelete, this.#subscriptions, [subscription]);
        rollback(signal, subscription.listener);
        throw error;
      }
      return subscription;
    }

    #unsubscribe(subscription) {
      if (!subscription || !apply(setDelete, this.#subscriptions, [subscription])) return;
      const {signal, listener} = subscription;
      try { remove(signal, listener); }
      finally { rollback(signal, listener); }
    }

    #detachSignals() {
      let failure;
      apply(setEach, this.#subscriptions, [subscription => {
        try { this.#unsubscribe(subscription); }
        catch (error) { failure ??= error; }
      }]);
      if (failure) throw failure;
    }

    #takeQuestion() {
      const question = this.#question;
      if (question) {
        this.#question = undefined;
        this.#prompt = question.previousPrompt;
      }
      return question;
    }

    #emitLine(line) {
      const question = this.#takeQuestion();
      if (question) {
        this.#unsubscribe(question.subscription);
        const {answer} = question;
        answer(line);
      } else this.emit('line', line);
    }

    #takeLine(state = this.#lineState) {
      const line = state.tail;
      state.tail = '';
      state.bytes = 0;
      return line;
    }

    #append(state, text, start, end) {
      if (end === start) return;
      if (end - start > lineLimit) limit();
      const part = apply(slice, text, [start, end]);
      let bytes = state.bytes + measureText(part, 'utf8');
      // Two direct string writes can divide a UTF-16 surrogate pair.
      const previous = apply(charCodeAt, state.tail, [state.tail.length - 1]);
      const next = apply(charCodeAt, part, [0]);
      if (previous >= 0xd800 && previous <= 0xdbff && next >= 0xdc00 && next <= 0xdfff) bytes -= 2;
      if (bytes > lineLimit) limit();
      state.tail += part;
      state.bytes = bytes;
    }

    #decodeInput(chunk) {
      if (typeof chunk === 'string') return {text: chunk, pending: this.#pendingUtf8};
      if (!isView(chunk))
        throw invalid('ERR_INVALID_ARG_TYPE', 'Expected input text or a byte view');
      return decodeUtf8Chunk(chunk, this.#pendingUtf8);
    }

    #inputStart(text) {
      const {returnAt} = this.#lineState;
      return returnAt !== undefined && now() - returnAt <= this.crlfDelay &&
        apply(charCodeAt, text, [0]) === 10 ? 1 : 0;
    }

    #consumeText(text, start, state, onLine, overLimit) {
      state.returnAt = undefined;
      visitParts(text, start, (from, to, delimited, terminalCR) => {
        try { this.#append(state, text, from, to); }
        catch (error) { overLimit(error); return false; }
        if (!delimited) return;
        if (terminalCR) state.returnAt = now();
        return onLine(this.#takeLine(state));
      });
    }

    close() {
      if (this.closed || this.#closing) return;
      this.#closing = true;
      let failure;
      try { this.pause(); }
      catch (error) { failure = error; }
      this.closed = true;
      try { this.#detachInput(); }
      catch (error) { failure ??= error; }
      try { this.#detachSignals(); }
      catch (error) { failure ??= error; }
      this.#takeQuestion();
      this.#takeLine();
      this.#pendingUtf8 = undefined;
      this.#lineState.returnAt = undefined;
      this.#closing = false;
      try { this.emit('close'); }
      catch (error) { failure ??= error; }
      if (failure) throw failure;
    }

    pause() {
      if (this.closed) throw afterClose();
      if (this.paused) return;
      this.input.pause();
      this.paused = true;
      this.emit('pause');
      return this;
    }

    resume() {
      if (this.closed) throw afterClose();
      if (!this.paused) return;
      this.input.resume();
      this.paused = false;
      this.emit('resume');
      return this;
    }

    write(data) {
      if (this.closed) throw afterClose();
      if (data === undefined) {
        if (this.paused) this.resume();
        return;
      }
      const {text, pending} = this.#decodeInput(data);
      const start = this.#inputStart(text);
      let prefix = this.#lineState.tail;
      // Validate the entire write before advancing decoder state or calling user code.
      const state = assign({__proto__: null}, this.#lineState);
      this.#consumeText(text, start, state, ignore, rethrow);
      assign(this.#lineState, state);
      this.#pendingUtf8 = pending;
      if (this.paused) this.resume();
      if (this.closed) return;
      visitParts(text, start, (from, to, delimited) => {
        if (!delimited) return;
        this.#emitLine(prefix + apply(slice, text, [from, to]));
        prefix = '';
        return !this.closed;
      });
    }

    setPrompt(prompt) { this.#prompt = prompt; }

    getPrompt() { return this.#prompt; }

    #writeOutput(text) {
      if (typeof text !== 'string') throw invalid('ERR_INVALID_ARG_TYPE', 'Expected a string prompt');
      this.output?.write(text);
    }

    prompt() {
      if (this.paused) this.resume();
      this.#writeOutput(this.#prompt);
    }

    clearLine() {
      this.#writeOutput('\r\n');
      this.line = '';
      this.cursor = 0;
    }

    static startQuestion(receiver, query, signal, answer, reject) {
      if (signal) {
        checkSignal(signal);
        if (signal.aborted) {
          if (reject) reject(aborted(signal));
          return;
        }
      }
      if (receiver.closed) throw afterClose();
      let subscription, question;
      try {
        if (signal) subscription = receiver.#subscribe(signal, () => {
          try { if (receiver.#takeQuestion()) receiver.clearLine(); }
          finally { if (reject) reject(aborted(signal)); }
        });
        if (!receiver.#question) {
          question = {answer, reject, subscription, previousPrompt: receiver.#prompt};
          receiver.#question = question;
          receiver.#prompt = query;
        }
        receiver.prompt();
      } catch (error) {
        if (question && receiver.#question === question) receiver.#takeQuestion();
        try { receiver.#unsubscribe(subscription); } catch {}
        throw error;
      }
    }
  }

  class CallbackInterface extends LineInterface {
    question(query, options, callback) {
      if (typeof options === 'function') callback = options;
      const signal = options !== null && typeof options === 'object' && options.signal;
      if (typeof callback === 'function' || signal)
        startQuestion(this, query, signal, typeof callback === 'function' ? callback : ignore);
    }
  }

  function Interface(input, output, completer, terminal) {
    return construct(CallbackInterface, [input, output, completer, terminal], new.target || Interface);
  }
  setPrototypeOf(Interface, LineInterface);
  Interface.prototype = CallbackInterface.prototype;
  Interface.prototype.constructor = Interface;

  function createInterface(input, output, completer, terminal) {
    return new Interface(input, output, completer, terminal);
  }

  const {startQuestion} = LineInterface;
  delete LineInterface.startQuestion;
  const PromiseInterface = class Interface extends LineInterface {
    question(query, options = undefined) {
      return new PromiseType((resolve, reject) => startQuestion(this, query, options?.signal, resolve, reject));
    }
  };
  const promises = {Interface: PromiseInterface,
    createInterface(input, output, completer, terminal) {
      return new PromiseInterface(input, output, completer, terminal);
    }
  };
  return {readline: {Interface, createInterface, promises}, promises};
})
