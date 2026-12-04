/* SPDX-License-Identifier: MIT */
(function (EventEmitter, buffer, abort, defer, limit, unsupported, lineLimit, historyItems, historyBytes,
           pasteLimit, escapeLimit, timers, listenerAdmission) {
  'use strict';

  const {apply, construct} = Reflect;
  const {on: addListener} = EventEmitter.prototype;
  const {assign, defineProperty, setPrototypeOf} = Object;
  const {charCodeAt, slice, codePointAt} = String.prototype;
  const {measureText, decodeUtf8Chunk} = buffer;
  const {isView} = ArrayBuffer;
  const {isArray} = Array;
  const sliceArray = Array.prototype.slice;
  const {isFinite, isInteger} = Number;
  const {max, min, floor} = Math;
  const {now} = Date;
  const {listen, remove, rollback} = abort;
  const {setTimeout, clearTimeout} = timers;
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

  const ESC = '\x1b';
  const CSI = ESC + '[';
  const PASTE_START = CSI + '200~';
  const PASTE_END = CSI + '201~';
  const arrows = {A: 'up', B: 'down', C: 'right', D: 'left', E: 'clear', F: 'end', H: 'home',
    P: 'f1', Q: 'f2', R: 'f3', S: 'f4', Z: 'tab'};
  const numericKeys = {1: 'home', 2: 'insert', 3: 'delete', 4: 'end', 5: 'pageup',
    6: 'pagedown', 7: 'home', 8: 'end', 11: 'f1', 12: 'f2', 13: 'f3', 14: 'f4',
    15: 'f5', 17: 'f6', 18: 'f7', 19: 'f8', 20: 'f9', 21: 'f10', 23: 'f11',
    24: 'f12', 200: 'paste-start', 201: 'paste-end'};
  const keySources = new WeakMap();
  const rawOwners = new WeakMap();

  function callbackOutput(stream, text, callback) {
    if (callback !== undefined && typeof callback !== 'function')
      throw invalid('ERR_INVALID_ARG_TYPE', 'Expected a callback');
    if (stream != null && text) return stream.write(text, callback);
    if (callback) defer(() => callback(null));
    return true;
  }

  function moveCursor(stream, dx, dy, callback) {
    let text = '';
    if (dx < 0) text += CSI + -dx + 'D';
    if (dx > 0) text += CSI + dx + 'C';
    if (dy < 0) text += CSI + -dy + 'A';
    if (dy > 0) text += CSI + dy + 'B';
    return callbackOutput(stream, text, callback);
  }

  function clearLine(stream, direction, callback) {
    return callbackOutput(stream, CSI + (direction < 0 ? '1' : direction > 0 ? '0' : '2') + 'K', callback);
  }

  function streamInput(input) {
    if (typeof input?.on !== 'function' || typeof input?.resume !== 'function' ||
        typeof input?.pause !== 'function' || typeof input?.removeListener !== 'function')
      throw invalid('ERR_INVALID_ARG_TYPE', 'Expected a readable input stream');
  }

  function parseKey(sequence) {
    const key = {sequence, name: undefined, ctrl: false, meta: false, shift: false};
    if (sequence === ESC || sequence === ESC + ESC) {
      key.name = 'escape';
      key.meta = true;
      return [undefined, key];
    }
    let text = sequence;
    if (text.startsWith(ESC)) {
      text = text.slice(1);
      if (text.startsWith(ESC)) {
        text = text.slice(1);
        key.meta = true;
      }
      if (text[0] === '[' || text[0] === 'O') {
        const final = text[text.length - 1];
        const parameters = text.slice(1, -1).split(';');
        const modifier = (+parameters[1] || 1) - 1;
        key.ctrl = Boolean(modifier & 4);
        key.shift = Boolean(modifier & 1);
        key.meta ||= Boolean(modifier & 2);
        const letter = final.toUpperCase();
        if (letter !== final) {
          if (text[0] === 'O') key.ctrl = true;
          else key.shift = true;
        }
        if (final === '$') key.shift = true;
        if (final === '^') key.ctrl = true;
        key.code = text[0] + (final === '~' || final === '$' || final === '^' ? parameters[0] : '') + final;
        key.name = final === '~' || final === '$' || final === '^'
          ? numericKeys[parameters[0]] : arrows[letter];
        if (text[1] === '[' && final >= 'A' && final <= 'E') key.name = 'f' + (final.charCodeAt(0) - 64);
        if (final === 'Z') key.shift = true;
        key.name ??= 'undefined';
        return [undefined, key];
      }
      key.meta = true;
    }
    const code = text.charCodeAt(0);
    if (code === 13) key.name = 'return';
    else if (code === 10) key.name = 'enter';
    else if (code === 9) key.name = 'tab';
    else if (code === 8 || code === 127) key.name = 'backspace';
    else if (code === 32) key.name = 'space';
    else if (code >= 1 && code <= 26) {
      key.name = String.fromCharCode(code + 96);
      key.ctrl = true;
    } else if (/^[a-z]$/i.test(text)) {
      key.name = text.toLowerCase();
      key.shift = text !== key.name;
    } else if (code < 32) {
      key.name = 'undefined';
      return [undefined, key];
    }
    return [key.meta ? undefined : text, key];
  }

  function incomplete(code, message) {
    return assign(new ErrorType(message), {code});
  }

  class KeypressSource {
    #source;
    #timeout;
    #timer;
    #escape = '';
    #escapeBytes = 0;
    #paste;
    #pasteBytes = 0;
    #marker = '';
    #utf8;
    #dataListener;
    #ownsFlow = false;
    #pausedForKeypress = false;
    users = 0;
    persistent = false;

    constructor(source, timeout) {
      this.#source = source;
      this.#timeout = timeout;
    }

    install() {
      this.#source.on('end', this.#end);
      this.#source.on('close', this.#dispose);
      this.#source.on('removeListener', this.#removed);
      listenerAdmission(this.#source, this.#prepareListener);
      if (this.#source.listenerCount('keypress')) this.#activate();
    }

    #activate() {
      if (this.#dataListener) return;
      const listener = chunk => this.#data(chunk, listener);
      try {
        // Reserve and attach through EventEmitter. Starting readable flow is
        // deferred until the public keypress subscription has committed.
        apply(addListener, this.#source, ['data', listener]);
        // A public newListener callback can have installed another keypress
        // subscriber while this data subscription was being admitted.
        if (this.#dataListener || keySources.get(this.#source) !== this) {
          this.#source.removeListener('data', listener);
          return;
        }
        this.#dataListener = listener;
        const flowing = this.#source.readableFlowing;
        this.#ownsFlow = flowing === null || (flowing === false && this.#pausedForKeypress);
        this.#pausedForKeypress = false;
        if (this.#ownsFlow) defer(() => {
          if (this.#dataListener === listener && this.#ownsFlow && this.#source.readableFlowing === flowing)
            this.#source.resume();
        });
      }
      catch (error) {
        if (this.#dataListener === listener) {
          try { this.#deactivate(); } catch {}
        }
        throw error;
      }
      return () => {
        if (this.#dataListener === listener && !this.#source.listenerCount('keypress')) this.#deactivate();
      };
    }

    #prepareListener = name => name === 'keypress' ? this.#activate() : undefined;

    #removed = name => {
      if (name === 'keypress' && !this.#source.listenerCount('keypress')) this.release();
    };

    release() {
      if (this.users || this.#source.listenerCount('keypress')) return;
      if (this.persistent) this.#deactivate();
      else this.#dispose();
    }

    #cancelTimer() {
      if (this.#timer !== undefined) clearTimeout(this.#timer);
      this.#timer = undefined;
    }

    #reset() {
      this.#cancelTimer();
      this.#escape = this.#marker = '';
      this.#paste = this.#utf8 = undefined;
      this.#escapeBytes = this.#pasteBytes = 0;
    }

    #deactivate = () => {
      const listener = this.#dataListener;
      this.#dataListener = undefined;
      let failure;
      try { this.#reset(); } catch (error) { failure = error; }
      const ownedFlow = this.#ownsFlow;
      this.#ownsFlow = false;
      if (listener) {
        try { this.#source.removeListener('data', listener); }
        catch (error) { failure ??= error; }
      }
      if (ownedFlow && !this.#dataListener) {
        try {
          if (this.#source.readableFlowing && !this.#source.listenerCount('data') &&
              !this.#source.listenerCount('readable')) {
            this.#pausedForKeypress = true;
            this.#source.pause();
          }
        } catch (error) { failure ??= error; }
      }
      if (failure) throw failure;
    };

    #dispose = () => {
      if (keySources.get(this.#source) !== this) return;
      keySources.delete(this.#source);
      let failure;
      try { listenerAdmission(this.#source, undefined); } catch (error) { failure = error; }
      try { this.#deactivate(); } catch (error) { failure ??= error; }
      for (const [name, handler] of [['removeListener', this.#removed], ['end', this.#end],
        ['close', this.#dispose]]) {
        try { this.#source.removeListener(name, handler); }
        catch (error) { failure ??= error; }
      }
      if (failure) throw failure;
    };

    rollback() { this.#dispose(); }

    #end = () => {
      const partial = this.#paste !== undefined ? incomplete('ERR_QAPLET_INCOMPLETE_PASTE', 'Unterminated bracketed paste') :
        this.#escape && this.#escape !== ESC ? incomplete('ERR_QAPLET_INCOMPLETE_ESCAPE', 'Unterminated escape sequence') : undefined;
      this.#dispose();
      if (partial) this.#source.emit('error', partial);
    };

    #expire = () => {
      this.#timer = undefined;
      const sequence = this.#escape;
      this.#escape = '';
      this.#escapeBytes = 0;
      if (sequence === ESC || sequence === ESC + ESC) {
        this.#source.emit('keypress', ...parseKey(sequence));
      } else if (sequence) {
        this.#source.emit('keypress', undefined, {sequence, name: 'undefined', ctrl: false, meta: false, shift: false});
      }
    };

    #appendPaste(text) {
      const bytes = this.#pasteBytes + measureText(text, 'utf8');
      if (bytes > pasteLimit) limit();
      this.#pasteBytes = bytes;
      this.#paste += text;
    }

    #next(character) {
      if (this.#paste !== undefined) {
        this.#marker += character;
        if (PASTE_END === this.#marker) {
          const text = this.#paste;
          this.#paste = undefined;
          this.#marker = '';
          this.#pasteBytes = 0;
          return [text, {sequence: PASTE_END, name: 'paste', ctrl: false, meta: false, shift: false}];
        }
        if (!PASTE_END.startsWith(this.#marker)) {
          const suffix = character === ESC ? ESC : '';
          this.#appendPaste(this.#marker.slice(0, this.#marker.length - suffix.length));
          this.#marker = suffix;
        }
        return;
      }
      if (!this.#escape && character !== ESC) return parseKey(character);

      const sequence = this.#escape + character;
      this.#escapeBytes += measureText(character, 'utf8');
      if (this.#escapeBytes > escapeLimit) limit();
      const prefix = sequence.startsWith(ESC + ESC) ? 2 : 1;
      const body = sequence.slice(prefix);
      const control = body[0] === '[' || body[0] === 'O';
      if (!body || (control && (body.length === 1 || body === '[[' || !/[\x40-\x7e$^]$/.test(body)))) {
        this.#escape = sequence;
        return;
      }
      this.#escape = '';
      this.#escapeBytes = 0;
      if (sequence === PASTE_START) {
        this.#paste = '';
        return;
      }
      return parseKey(sequence);
    }

    #data(chunk, listener) {
      if (this.#dataListener !== listener || !this.#source.listenerCount('keypress')) return;
      const {text, pending} = decodeInput(chunk, this.#utf8);
      this.#utf8 = pending;
      if (!text) return;
      this.#cancelTimer();
      for (const character of text) {
        let key;
        try { key = this.#next(character); }
        catch (error) {
          this.#reset();
          this.#source.emit('error', error);
          return;
        }
        if (key) this.#source.emit('keypress', ...key);
        if (this.#dataListener !== listener) return;
      }
      if (this.#escape) {
        try { this.#timer = setTimeout(this.#expire, this.#timeout); }
        catch (error) {
          this.#reset();
          this.#source.emit('error', error);
        }
      }
    }
  }

  function getKeypressSource(input, timeout, owner) {
    if (!(input instanceof EventEmitter)) throw invalid('ERR_INVALID_ARG_TYPE', 'Expected an EventEmitter input');
    let parser = keySources.get(input);
    const fresh = !parser;
    if (fresh) {
      parser = new KeypressSource(input, timeout);
      keySources.set(input, parser);
    }
    if (owner) parser.users++;
    else parser.persistent = true;
    try { if (fresh) parser.install(); }
    catch (error) {
      try { parser.rollback(); } catch {}
      throw error;
    }
    return parser;
  }

  function emitKeypressEvents(input, options = {}) {
    streamInput(input);
    const timeout = options.escapeCodeTimeout ?? 500;
    if (!isFinite(timeout)) throw invalid('ERR_INVALID_ARG_VALUE', 'Invalid escapeCodeTimeout');
    getKeypressSource(input, timeout, false);
  }

  function decodeInput(chunk, pending) {
    if (typeof chunk === 'string') return {text: chunk, pending};
    if (!isView(chunk)) throw invalid('ERR_INVALID_ARG_TYPE', 'Expected input text or a byte view');
    return decodeUtf8Chunk(chunk, pending);
  }

  function leftIndex(text, cursor) {
    if (cursor < 2) return max(0, cursor - 1);
    return cursor - (apply(codePointAt, text, [cursor - 2]) > 0xffff ? 2 : 1);
  }

  function rightIndex(text, cursor) {
    return min(text.length, cursor + (apply(codePointAt, text, [cursor]) > 0xffff ? 2 : 1));
  }

  function utf8SpliceBytes(line, bytes, start, end, text) {
    // Only nearby code points can change the UTF-8 measurement across a splice.
    const from = leftIndex(line, start);
    const to = rightIndex(line, end);
    const removed = line.slice(from, to);
    const replacement = line.slice(from, start) + text + line.slice(end, to);
    return bytes - measureText(removed, 'utf8') + measureText(replacement, 'utf8');
  }

  const combining = /\p{Mark}/u;
  const ansi = /\x1b(?:\[[0-?]*[ -/]*[@-~]|\][^\x07]*(?:\x07|\x1b\\))/g;

  function displayPosition(text, count, tab, position = {cell: 0, row: 0}) {
    for (const character of text) {
      const code = apply(codePointAt, character, [0]);
      if (code === 10 || code === 13) {
        position.cell = 0;
        if (code === 10) position.row++;
        continue;
      }
      if (code === 9) {
        position.cell += tab - position.cell % tab;
      } else if (code >= 32 && code !== 127 && code !== 0x200d && !combining.test(character)) {
        const wide = (code >= 0x1100 && code <= 0x115f) || (code >= 0x2e80 && code <= 0xa4cf) ||
          (code >= 0xac00 && code <= 0xd7a3) || (code >= 0xf900 && code <= 0xfaff) ||
          (code >= 0xff01 && code <= 0xff60) || (code >= 0x1f300 && code <= 0x1faff) ||
          (code >= 0x20000 && code <= 0x3fffd);
        if (wide && position.cell === count - 1) {
          position.row++;
          position.cell = 0;
        }
        position.cell += wide ? 2 : 1;
      }
      position.row += floor(position.cell / count);
      position.cell %= count;
    }
    return position;
  }

  class LineInterface extends EventEmitter {
    #source;
    #output;
    #terminal;
    #parser;
    #rawOwner = false;
    #line = '';
    #lineBytes = 0;
    #screenPosition;
    #terminalCR;
    #pendingUtf8;
    #lineState = {__proto__: null, tail: '', bytes: 0, returnAt: undefined};
    #prompt = '> ';
    #question;
    #subscriptions = new SignalSet();
    #closing = false;
    #history = [];
    #historySize = 30;
    #historyBytes = 0;
    #historyIndex = -1;
    #originalLine = '';
    #removeHistoryDuplicates;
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
      if (this.closed) return;
      if (this.#terminal) this.#terminalFailure(error);
      else this.emit('error', error);
    };
    #onClose = () => this.close();
    #onEnd = () => {
      if (this.closed) return;
      const tail = this.#terminal ? this.line : this.#takeLine();
      try { if (tail.length) this.emit('line', tail); }
      finally {
        if (this.#terminal) this.#finishKey(false);
        else this.close();
      }
    };
    #onKeypress = (text, key) => {
      if (this.closed) return;
      try { this.#edit(text, key, false); }
      catch (error) { this.#terminalFailure(error); }
    };
    #onResize = () => {
      if (this.closed) return;
      try { this.#refresh(); }
      catch (error) { this.#terminalFailure(error); }
    };

    constructor(input, output, completer, terminal) {
      super();
      let delay, prompt, signal, tabSize, escapeCodeTimeout, history, historySize, removeHistoryDuplicates;
      if (input?.input) {
        ({output, completer, terminal, crlfDelay: delay, prompt, signal,
          tabSize, escapeCodeTimeout, history, historySize, removeHistoryDuplicates} = input);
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
      if (terminal && completer) unsupported();
      streamInput(input);
      this.#source = this.input = input;
      this.#output = this.output = output;
      this.completer = completer;
      this.#terminal = this.terminal = Boolean(terminal);
      if (this.#terminal) {
        // Public assignments and input edits share one bounded draft.
        defineProperty(this, 'line', {enumerable: true, get: () => this.#line, set: line => {
          if (typeof line !== 'string') throw invalid('ERR_INVALID_ARG_TYPE', 'Expected line text');
          this.#lineBytes = this.#measureLine(line);
          this.#line = line;
        }});
        this.cursor = 0;
      } else this.line = '';
      this.#removeHistoryDuplicates = Boolean(removeHistoryDuplicates);
      this.tabSize = tabSize ?? 8;
      this.escapeCodeTimeout = escapeCodeTimeout ?? 500;
      if (prompt !== undefined) this.setPrompt(prompt);
      if (signal) checkSignal(signal);
      this.crlfDelay = delay ? max(100, delay) : 100;
      try {
        const preaborted = signal && signal.aborted;
        input.on('error', this.#onError);
        input.on('close', this.#onClose);
        if (this.#terminal) this.#parser = getKeypressSource(input, this.escapeCodeTimeout, true);
        input.on('end', this.#onEnd);
        if (signal && !preaborted) this.#subscribe(signal, () => this.close());
        if (this.#terminal) {
          input.on('keypress', this.#onKeypress);
          if (typeof input.setRawMode === 'function') {
            let owners = rawOwners.get(input);
            if (!owners) {
              owners = {count: 0, inherited: input.isRaw === true};
              input.setRawMode(true);
              rawOwners.set(input, owners);
            }
            owners.count++;
            this.#rawOwner = true;
          }
          output?.on?.('resize', this.#onResize);
          if (output !== input) output?.on?.('error', this.#onError);
        } else {
          input.on('data', this.#onData);
        }
        input.resume();
        if (preaborted) defer(() => this.close());
      } catch (error) {
        try { this.#detachInput(true); } catch {}
        try { this.#detachSignals(); } catch {}
        throw error;
      }
    }

    #detachInput(constructionFailed = false) {
      let failure;
      for (const [event, listener] of [
        ['error', this.#onError], ['data', this.#onData], ['end', this.#onEnd],
        ['close', this.#onClose], ['keypress', this.#onKeypress]
      ]) {
        try { this.#source.removeListener(event, listener); }
        catch (error) { failure ??= error; }
      }
      if (this.#parser) {
        this.#parser.users--;
        try { this.#parser.release(); }
        catch (error) { failure ??= error; }
        this.#parser = undefined;
      }
      if (this.#terminal) {
        try { this.#output?.removeListener?.('resize', this.#onResize); }
        catch (error) { failure ??= error; }
        if (this.#output !== this.#source) {
          try { this.#output?.removeListener?.('error', this.#onError); }
          catch (error) { failure ??= error; }
        }
      }
      if (this.#rawOwner) {
        this.#rawOwner = false;
        const owners = rawOwners.get(this.#source);
        if (!--owners.count) {
          rawOwners.delete(this.#source);
          try {
            if (!this.#source.destroyed || this.#source.isRaw !== false)
              this.#source.setRawMode(constructionFailed && owners.inherited);
          }
          catch (error) { failure ??= error; }
        }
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
      this.#historyBytes = bytes;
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
      return decodeInput(chunk, this.#pendingUtf8);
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

    #terminalFailure(error) {
      if (this.closed) throw error;
      const question = this.#takeQuestion();
      let failure;
      try {
        if (question?.reject) question.reject(error);
        else this.emit('error', error);
      } catch (raised) { failure = raised; }
      try { this.close(); }
      catch (raised) { failure ??= raised; }
      if (failure) throw failure;
    }

    #columns() {
      const columns = this.output?.columns;
      return isInteger(columns) && columns > 0 ? columns : Infinity;
    }

    #redraw(line, cursorIndex, screen, columns) {
      const prompt = this.#prompt;
      const text = prompt + line;
      const end = displayPosition(text.replace(ansi, ''), columns, this.tabSize);
      const cursor = cursorIndex === line.length ? end :
        displayPosition((prompt + line.slice(0, cursorIndex)).replace(ansi, ''), columns, this.tabSize);
      const previousRow = screen?.row || 0;
      const up = previousRow ? CSI + previousRow + 'A' : '';
      const toColumn = CSI + (cursor.cell + 1) + 'G';
      const back = end.row > cursor.row ? CSI + (end.row - cursor.row) + 'A' : '';
      return {text: up + CSI + '1G' + CSI + '0J' + text + (end.cell ? '' : ' ') + back + toColumn, cursor};
    }

    #refresh(cursor = this.cursor) {
      if (this.output == null) return;
      const frame = this.#redraw(this.line, cursor, this.#screenPosition, this.#columns());
      this.#writeOutput(frame.text);
      this.#screenPosition = frame.cursor;
    }

    #measureLine(line) {
      if (line.length > lineLimit) limit();
      const bytes = measureText(line, 'utf8');
      if (bytes > lineLimit) limit();
      return bytes;
    }

    #editedLine(line, bytes, cursor) {
      this.#line = line;
      this.#lineBytes = bytes;
      this.cursor = cursor;
    }

    #renderEdit(line, cursor, text, append, screen, columns) {
      if (append && screen && !/[\x00-\x1f\x7f]/.test(text)) {
        const next = displayPosition(text, columns, this.tabSize, {...screen});
        if (next.row === screen.row && next.cell) return {text, cursor: next};
      }
      return this.#redraw(line, cursor, screen, columns);
    }

    #splice(start, end, text) {
      if (text.length > lineLimit) limit();
      start = min(this.line.length, max(0, floor(start) || 0));
      end = min(this.line.length, max(start, floor(end) || 0));
      const bytes = utf8SpliceBytes(this.line, this.#lineBytes, start, end, text);
      if (bytes > lineLimit) limit();
      const append = start === this.line.length && this.cursor === start;
      const line = this.line.slice(0, start) + text + this.line.slice(end);
      const cursor = start + text.length;
      if (this.output != null) {
        const frame = this.#renderEdit(line, cursor, text, append, this.#screenPosition, this.#columns());
        this.#writeOutput(frame.text);
        this.#screenPosition = frame.cursor;
      }
      this.#editedLine(line, bytes, cursor);
    }

    #move(cursor) {
      if (this.cursor === cursor) return;
      this.#refresh(cursor);
      this.cursor = cursor;
    }

    #historyPlan(line, entries, retained, question, size = floor(this.#historySize)) {
      if (!size || !line.trim() || question || entries[0] === line) return;
      const bytes = measureText(line, 'utf8');
      const duplicate = this.#removeHistoryDuplicates ? entries.indexOf(line) : -1;
      const unique = duplicate < 0 ? entries : entries.filter((_, index) => index !== duplicate);
      const keep = min(size - 1, unique.length);
      if (keep >= historyItems) limit();
      if (duplicate >= 0) retained -= bytes;
      for (let index = keep; index < unique.length; index++)
        retained -= measureText(unique[index], 'utf8');
      if (retained + bytes > historyBytes) limit();
      return {entries: [line, ...unique.slice(0, keep)], bytes: retained + bytes};
    }

    #recall(offset) {
      const index = min(this.#history.length - 1, max(-1, this.#historyIndex + offset));
      if (index === this.#historyIndex) return;
      const line = index < 0 ? this.#originalLine : this.#history[index];
      const original = this.line;
      this.#splice(0, this.line.length, line);
      if (this.#historyIndex < 0) this.#originalLine = original;
      this.#historyIndex = index;
    }

    #submit(history, returnAt, direct) {
      const line = this.line;
      this.clearLine();
      if (history) {
        this.#history = history.entries;
        this.#historyBytes = history.bytes;
      }
      this.#terminalCR = returnAt;
      this.#historyIndex = -1;
      this.#originalLine = '';
      if (direct && this.paused) this.resume();
      if (history) this.emit('history', this.history);
      this.#emitLine(line);
    }

    #finishKey(cancelled) {
      const question = this.#takeQuestion();
      if (question?.reject) {
        const error = cancelled ? aborted({reason: 'Ctrl+C'}) :
          incomplete('ERR_USE_AFTER_CLOSE', 'End of readline input');
        question.reject(error);
      }
      this.close();
    }

    #wordLeft() {
      const match = /(?:\S+\s*|\s+)$/.exec(this.line.slice(0, this.cursor));
      return this.cursor - (match?.[0].length || 0);
    }

    #wordRight() {
      const match = /^(?:\s*\S+\s*|\s+)/.exec(this.line.slice(this.cursor));
      return this.cursor + (match?.[0].length || 0);
    }

    #control(key) {
      const {name, shift} = key;
      const cursor = this.cursor, length = this.line.length;
      switch (name) {
        case 'c':
          if (this.listenerCount('SIGINT')) this.emit('SIGINT');
          else this.#finishKey(true);
          break;
        case 'd':
          if (!length) this.#finishKey(false);
          else if (cursor < length) this.#splice(cursor, rightIndex(this.line, cursor), '');
          break;
        case 'a': this.#move(0); break;
        case 'e': this.#move(length); break;
        case 'b': this.#move(leftIndex(this.line, cursor)); break;
        case 'f': this.#move(rightIndex(this.line, cursor)); break;
        case 'h': this.#splice(leftIndex(this.line, cursor), cursor, ''); break;
        case 'u': this.#splice(0, cursor, ''); break;
        case 'k': this.#splice(cursor, length, ''); break;
        case 'w':
        case 'backspace': this.#splice(shift ? 0 : this.#wordLeft(), cursor, ''); break;
        case 'delete': this.#splice(cursor, shift ? length : this.#wordRight(), ''); break;
        case 'left': this.#move(this.#wordLeft()); break;
        case 'right': this.#move(this.#wordRight()); break;
        case 'p': this.#recall(1); break;
        case 'n': this.#recall(-1); break;
        case 'l':
          if (this.output != null) {
            const frame = this.#redraw(this.line, this.cursor, undefined, this.#columns());
            this.#writeOutput(CSI + '1;1H' + CSI + '0J' + frame.text);
            this.#screenPosition = frame.cursor;
          }
          break;
      }
    }

    #meta(name) {
      switch (name) {
        case 'b':
        case 'left': this.#move(this.#wordLeft()); break;
        case 'f':
        case 'right': this.#move(this.#wordRight()); break;
        case 'd':
        case 'delete': this.#splice(this.cursor, this.#wordRight(), ''); break;
        case 'backspace': this.#splice(this.#wordLeft(), this.cursor, ''); break;
      }
    }

    #scanTerminalText(text, initial, visit) {
      let {line, cursor, entries, historyBytes, question, size} = initial;
      let bytes = this.#lineBytes;
      visitParts(text, 0, (from, to, delimited) => {
        if (to - from > lineLimit) limit();
        const part = text.slice(from, to);
        const append = cursor === line.length;
        line = line.slice(0, cursor) + part + line.slice(cursor);
        bytes = this.#measureLine(line);
        cursor += part.length;
        const history = delimited ? this.#historyPlan(line, entries, historyBytes, question, size) : undefined;
        if (visit(line, cursor, part, append, delimited, history) === false) return false;
        if (delimited) {
          if (history) {
            entries = history.entries;
            historyBytes = history.bytes;
          }
          question = false;
          line = '';
          cursor = bytes = 0;
        }
      });
      return {line, cursor, bytes, entries, historyBytes};
    }

    #terminalText(text, direct) {
      if (!text) {
        if (direct && this.paused) this.resume();
        return;
      }
      if (!/[\r\n\u2028\u2029]/.test(text)) {
        this.#splice(this.cursor, this.cursor, text);
        this.#terminalCR = undefined;
        if (direct && this.paused && !this.closed) this.resume();
        return;
      }

      const initial = {
        line: this.line, cursor: min(this.line.length, max(0, floor(this.cursor) || 0)),
        entries: this.#history, historyBytes: this.#historyBytes,
        question: this.#question !== undefined, size: floor(this.#historySize)
      };
      const frames = this.output == null ? undefined : [];
      const columns = this.#columns();
      let screen = this.#screenPosition;
      const accepted = this.#scanTerminalText(text, initial, (line, cursor, part, append, delimited) => {
        if (frames && part) {
          const frame = this.#renderEdit(line, cursor, part, append, screen, columns);
          frames.push(frame.text);
          screen = frame.cursor;
        }
        if (frames && delimited) {
          frames.push(this.#clearFrame(line, screen, columns));
          screen = undefined;
        }
      });
      // Admit the complete redraw before consuming input or delivering a line.
      if (frames) this.#writeOutput(frames.join(''));
      this.#editedLine(accepted.line, accepted.bytes, accepted.cursor);
      this.#history = accepted.entries;
      this.#historyBytes = accepted.historyBytes;
      this.#screenPosition = screen;
      this.#terminalCR = undefined;
      this.#historyIndex = -1;
      this.#originalLine = '';
      if (direct && this.paused) this.resume();
      // Replay the admitted lines against the entry snapshot. Reentrant user
      // writes act on the committed tail and cannot revalidate this write.
      this.#scanTerminalText(text, initial, (line, _cursor, _part, _append, delimited, history) => {
        if (this.closed) return false;
        if (history) this.emit('history', apply(sliceArray, history.entries, []));
        if (delimited) this.#emitLine(line);
        return !this.closed;
      });
    }

    #edit(text, key, direct) {
      const {name, ctrl, meta} = key || {};
      if (name === 'escape') {
        if (direct && this.paused) this.resume();
        return;
      }
      if (!ctrl && !meta && (name === undefined || name === 'paste' || name === 'space' ||
          name === 'tab' || !/^(?:return|enter|backspace|delete|left|right|home|end|up|down)$/.test(name))) {
        this.#terminalText(text, direct);
        return;
      }
      const submit = !ctrl && !meta && (name === 'return' ||
        (name === 'enter' && (this.#terminalCR === undefined || now() - this.#terminalCR > this.crlfDelay)));
      if (submit) {
        const history = this.#historyPlan(this.line, this.#history, this.#historyBytes, this.#question !== undefined);
        this.#submit(history, name === 'return' ? now() : undefined, direct);
        return;
      }
      const cursor = this.cursor;
      if (ctrl) this.#control(key);
      else if (meta) this.#meta(name);
      else switch (name) {
        case 'backspace': this.#splice(leftIndex(this.line, cursor), cursor, ''); break;
        case 'delete': this.#splice(cursor, rightIndex(this.line, cursor), ''); break;
        case 'left': this.#move(leftIndex(this.line, cursor)); break;
        case 'right': this.#move(rightIndex(this.line, cursor)); break;
        case 'home': this.#move(0); break;
        case 'end': this.#move(this.line.length); break;
        case 'up': this.#recall(1); break;
        case 'down': this.#recall(-1); break;
      }
      this.#terminalCR = undefined;
      if (direct && this.paused && !this.closed) this.resume();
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
      this.#originalLine = '';
      this.#screenPosition = this.#terminalCR = undefined;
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

    write(data, key) {
      if (this.closed) throw afterClose();
      if (this.terminal && this.#terminal) {
        if (data != null && typeof data !== 'string' && !isView(data))
          throw invalid('ERR_INVALID_ARG_TYPE', 'Expected input text or a byte view');
        const decoded = isView(data) ? this.#decodeInput(data) : undefined;
        this.#edit(decoded ? decoded.text : data, key, true);
        if (decoded && !this.closed) this.#pendingUtf8 = decoded.pending;
        return;
      }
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

    prompt(preserveCursor) {
      if (this.closed && this.paused) throw afterClose();
      if (this.terminal && this.#terminal) {
        if (typeof this.#prompt !== 'string')
          throw invalid('ERR_INVALID_ARG_TYPE', 'Expected a string prompt');
        this.#refresh(preserveCursor ? this.cursor : 0);
        if (!preserveCursor) this.cursor = 0;
        if (this.paused && !this.closed) this.resume();
      } else {
        if (this.paused) this.resume();
        this.#writeOutput(this.#prompt);
      }
    }

    #clearFrame(line, screen, columns) {
      if (screen) {
        const end = displayPosition((this.#prompt + line).replace(ansi, ''), columns, this.tabSize);
        if (end.row > screen.row) return CSI + (end.row - screen.row) + 'B\r\n';
      }
      return '\r\n';
    }

    clearLine() {
      this.#writeOutput(this.#clearFrame(this.line, this.#screenPosition, this.#columns()));
      if (this.#terminal) this.#editedLine('', 0, 0);
      else {
        this.line = '';
        this.cursor = 0;
      }
      this.#screenPosition = undefined;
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
  return {readline: {Interface, createInterface, promises, emitKeypressEvents, moveCursor, clearLine}, promises};
})
