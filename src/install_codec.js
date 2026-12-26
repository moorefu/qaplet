// SPDX-License-Identifier: MIT
((create, process, close, fs, Buffer) => {
  const {openSync, closeSync, readSync, writeSync, unlinkSync, lstatSync, realpathSync} = fs;
  const {alloc, from} = Buffer;
  const {Error, TypeError, RangeError, Uint8Array} = globalThis;
  const {isSafeInteger} = Number;
  const ta = Object.getPrototypeOf(Uint8Array.prototype);
  const getter = name => Function.prototype.call.bind(Object.getOwnPropertyDescriptor(ta, name).get);
  const size = getter('byteLength'), backing = getter('buffer'), start = getter('byteOffset');
  const empty = new Uint8Array(0);
  const maximum = 256 * 1024 * 1024;

  function checkSignal(signal) {
    if (signal?.aborted) {
      const error = new Error('Codec cancelled');
      error.name = 'AbortError';
      error.code = 'ABORT_ERR';
      throw error;
    }
  }

  // Synchronous. Borrow the input through the last callback. Each emitted
  // Buffer belongs to the caller. Only finish confirms the complete trailer.
  function createCodec(mode, options = {}) {
    const kind = mode === 'gzip' ? 0 : mode === 'gunzip' ? 1 : mode === 'xz' ? 2 :
      mode === 'deflate' ? 3 : mode === 'inflate' ? 4 :
      mode === 'deflateRaw' ? 5 : mode === 'inflateRaw' ? 6 : -1;
    if (kind < 0) throw new TypeError('Expected gzip, gunzip, xz, deflate, inflate, deflateRaw or inflateRaw');
    if (!options || typeof options !== 'object') throw new TypeError('Expected codec options');
    const {maxOutputBytes = maximum, signal, windowBits = 15} = options;
    if (!isSafeInteger(maxOutputBytes) || maxOutputBytes < 0 || maxOutputBytes > maximum)
      throw new RangeError('Invalid maxOutputBytes');
    if (!isSafeInteger(windowBits)) throw new RangeError('Invalid windowBits');
    checkSignal(signal);
    let token = create(kind, maxOutputBytes, windowBits);
    let busy = false;

    function dispose() {
      if (token !== null) close(token);
      token = null;
    }
    function check() {
      checkSignal(signal);
      if (token === null) throw new Error('Codec closed');
    }
    function* steps(input, action) {
      if (busy) throw new Error('Codec busy');
      if (token === null) throw new Error('Codec closed');
      busy = true;
      try {
        // Matches the private operation enum in install_codec.c.
        const operation = action === 'write' ? 0 : action === 'finish' ? 1 :
          action === 'flush' ? 2 : action === 'full' ? 3 : action === 'reset' ? 4 : -1;
        if (operation < 0) throw new TypeError('Invalid codec action');
        // Fix the span before invoking user code, even for resizable buffers.
        const length = size(input);
        const view = new Uint8Array(backing(input), start(input), length);
        let offset = 0;
        do {
          check();
          const {read, data, done} = process(token, view, offset, operation);
          offset += read;
          yield data === null ? null : from(data);
          check();
          if (done) break;
        } while (action !== 'write' || offset < length);
      } catch (error) {
        dispose();
        throw error;
      } finally {
        busy = false;
        if (action === 'finish') dispose();
      }
    }
    function run(input, emit, action) {
      if (typeof emit !== 'function') {
        if (!busy) dispose();
        throw new TypeError('Expected output callback');
      }
      try {
        for (const data of steps(input, action)) if (data !== null) emit(data);
      } catch (error) {
        if (!busy) dispose();
        throw error;
      }
    }
    return {
      steps,
      process(chunk, emit) { run(chunk, emit, 'write'); },
      flush(emit) { run(empty, emit, 'flush'); },
      finish(emit) { run(empty, emit, 'finish'); },
      close: dispose
    };
  }

  function transfer(codec, input, output) {
    let total = 0;
    function write(chunk) {
      const length = size(chunk);
      let offset = 0;
      while (offset < length) {
        const n = writeSync(output, chunk, offset, length - offset, null);
        if (!n) throw new Error('Codec write made no progress');
        offset += n;
      }
      total += length;
    }
    const buffer = alloc(32768);
    for (;;) {
      const n = readSync(input, buffer, 0, size(buffer), null);
      if (!n) break;
      codec.process(new Uint8Array(backing(buffer), start(buffer), n), write);
    }
    codec.finish(write);
    return total;
  }

  // The destination must be new. Remove only our partial file on failure.
  function codecFileSync(mode, source, destination, options) {
    if (typeof source !== 'string' || typeof destination !== 'string')
      throw new TypeError('Expected source and destination paths');
    const codec = createCodec(mode, options);
    let created = false, owner;
    try {
      const input = openSync(source, 'r');
      try {
        const output = openSync(destination, 'wx', 0o600);
        created = true;
        try {
          // Keep cleanup bound to the opened file across user signal getters.
          owner = lstatSync(destination);
          destination = realpathSync(destination);
          return transfer(codec, input, output);
        }
        finally { closeSync(output); }
      } finally { closeSync(input); }
    } catch (error) {
      if (created) {
        const current = lstatSync(destination, {throwIfNoEntry: false});
        if (current && (!owner || (owner.dev === current.dev && owner.ino === current.ino)))
          unlinkSync(destination);
      }
      throw error;
    } finally { codec.close(); }
  }
  return {createCodec, codecFileSync};
})
