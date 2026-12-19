// SPDX-License-Identifier: MIT
((start, append, finish, Buffer) => {
  const from = Buffer.from.bind(Buffer);
  const isView = ArrayBuffer.isView;
  const encode = Function.prototype.call.bind(Buffer.prototype.toString);
  const lower = Function.prototype.call.bind(String.prototype.toLowerCase);
  function fail(code, message) {
    const e = new TypeError(message);
    e.code = code;
    throw e;
  }
  class Hash {
    #token = start();
    #check() {
      if (this.#token === null) fail('ERR_CRYPTO_HASH_FINALIZED', 'Digest already called');
    }
    update(input, encoding) {
      this.#check();
      if (typeof input === 'string') {
        if (encoding !== undefined && encoding !== 'utf8' && encoding !== 'utf-8')
          fail('ERR_QAPLET_UNSUPPORTED', 'Only UTF-8 input is supported');
        input = from(input, 'utf8');
      }
      if (!isView(input)) fail('ERR_INVALID_ARG_TYPE', 'Expected a string or typed array');
      // Validation throws before mutation. Only backend failure consumes the token.
      const failure = append(this.#token, input);
      if (failure !== undefined) {
        this.#token = null;
        throw failure;
      }
      return this;
    }
    digest(encoding) {
      this.#check();
      if (encoding !== undefined && encoding !== 'hex')
        fail('ERR_QAPLET_UNSUPPORTED', 'Use hex or omit the encoding');
      const token = this.#token;
      this.#token = null;
      const bytes = from(finish(token));
      return encoding === 'hex' ? encode(bytes, 'hex') : bytes;
    }
  }
  function createHash(algorithm, options) {
    if (typeof algorithm !== 'string') fail('ERR_INVALID_ARG_TYPE', 'Expected a hash name');
    const name = lower(algorithm);
    if ((name !== 'sha256' && name !== 'sha-256') || options !== undefined)
      fail('ERR_QAPLET_UNSUPPORTED', 'Only SHA-256 without options is supported');
    return new Hash();
  }
  return {createHash};
})
