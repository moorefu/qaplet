/* SPDX-License-Identifier: MIT */
(function (EventEmitter, buffer, limit, unsupported, lineLimit) {
  'use strict';

  const {apply, construct} = Reflect;
  const {assign, setPrototypeOf} = Object;
  const {charCodeAt, slice} = String.prototype;
  const {decode} = TextDecoder.prototype;
  const Decoder = TextDecoder;
  const {measureText} = buffer;
  const {isView} = ArrayBuffer;
  const {max} = Math;
  const {now} = Date;
  const ErrorType = Error, TypeErrorType = TypeError;
  const invalid = (code, message) => assign(new TypeErrorType(message), {code});
  const afterClose = () => assign(new ErrorType('Readline was closed'), {code: 'ERR_USE_AFTER_CLOSE'});
  const streamDecode = {__proto__: null, stream: true};

  class LineInterface extends EventEmitter {
    #decoder = new Decoder('utf-8', {__proto__: null, ignoreBOM: true});
    #tail = '';
    #bytes = 0;
    #returnAt;
    #onData = chunk => {
      if (this.closed) return;
      this.#consume(chunk, error => {
        try { this.emit('error', error); }
        finally { this.close(); }
      });
    };
    #onError = error => {
      if (!this.closed) this.emit('error', error);
    };
    #onEnd = () => {
      if (this.closed) return;
      const tail = this.#takeLine();
      try { if (tail.length) this.emit('line', tail); }
      finally { this.close(); }
    };

    constructor(input, output, completer, terminal) {
      super();
      let delay;
      if (input?.input) {
        ({output, completer, terminal, crlfDelay: delay} = input);
        input = input.input;
      }
      if (terminal === undefined) terminal = output?.isTTY;
      if (terminal) unsupported();
      if (typeof input?.on !== 'function' || typeof input?.resume !== 'function' ||
          typeof input?.pause !== 'function' || typeof input?.removeListener !== 'function')
        throw invalid('ERR_INVALID_ARG_TYPE', 'Expected a readable input stream');
      this.input = input;
      this.output = output;
      this.completer = completer;
      this.terminal = false;
      this.line = '';
      this.crlfDelay = delay ? max(100, delay) : 100;
      try {
        input.on('error', this.#onError);
        input.on('data', this.#onData);
        input.on('end', this.#onEnd);
        input.resume();
      } catch (error) {
        this.#detach();
        throw error;
      }
    }

    #detach() {
      for (const [event, listener] of [['error', this.#onError], ['data', this.#onData], ['end', this.#onEnd]])
        this.input.removeListener(event, listener);
    }

    #takeLine() {
      const line = this.#tail;
      this.#tail = '';
      this.#bytes = 0;
      return line;
    }

    #append(text, start, end) {
      if (end === start) return;
      if (end - start > lineLimit) limit();
      const part = apply(slice, text, [start, end]);
      let bytes = this.#bytes + measureText(part, 'utf8');
      // Two direct string writes can divide a UTF-16 surrogate pair.
      const previous = apply(charCodeAt, this.#tail, [this.#tail.length - 1]);
      const next = apply(charCodeAt, part, [0]);
      if (previous >= 0xd800 && previous <= 0xdbff && next >= 0xdc00 && next <= 0xdfff) bytes -= 2;
      if (bytes > lineLimit) limit();
      this.#tail += part;
      this.#bytes = bytes;
    }

    #consume(chunk, overLimit) {
      if (chunk === undefined) return;
      if (typeof chunk !== 'string' && !isView(chunk))
        throw invalid('ERR_INVALID_ARG_TYPE', 'Expected input text or a byte view');
      const text = typeof chunk === 'string' ? chunk : apply(decode, this.#decoder, [chunk, streamDecode]);
      let start = 0;
      if (this.#returnAt !== undefined) {
        if (now() - this.#returnAt <= this.crlfDelay && apply(charCodeAt, text, [0]) === 10) start = 1;
        this.#returnAt = undefined;
      }
      for (let index = start; index <= text.length; index++) {
        const code = apply(charCodeAt, text, [index]);
        if (index !== text.length && code !== 10 && code !== 13 && code !== 0x2028 && code !== 0x2029)
          continue;
        try { this.#append(text, start, index); }
        catch (error) { return overLimit(error); }
        if (index === text.length) break;
        if (code === 13) {
          if (apply(charCodeAt, text, [index + 1]) === 10) index++;
          else if (index + 1 === text.length) this.#returnAt = now();
        }
        start = index + 1;
        this.emit('line', this.#takeLine());
        if (this.closed) break;
      }
    }

    close() {
      if (this.closed) return;
      this.pause();
      this.closed = true;
      this.#detach();
      this.#takeLine();
      this.#decoder = undefined;
      this.emit('close');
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
      if (this.paused) this.resume();
      this.#consume(data, error => { throw error; });
    }
  }

  function Interface(input, output, completer, terminal) {
    return construct(LineInterface, [input, output, completer, terminal], new.target || Interface);
  }
  setPrototypeOf(Interface, LineInterface);
  Interface.prototype = LineInterface.prototype;
  Interface.prototype.constructor = Interface;

  function createInterface(input, output, completer, terminal) {
    return new Interface(input, output, completer, terminal);
  }

  return {readline: {Interface, createInterface}};
})
