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
  // Only the Network provider offers additional digests and Base64 output.
  const wide = start(null) === 'sha512';
  class Hash {
    #token;
    constructor(width) {
      this.#token = wide && (width === '160' || width === '384' || width === '512') ? start(width) : start();
    }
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
      if (encoding !== undefined && encoding !== 'hex' && !(wide && encoding === 'base64'))
        fail('ERR_QAPLET_UNSUPPORTED', wide ? 'Use hex, base64 or omit the encoding'
                                            : 'Use hex or omit the encoding');
      const token = this.#token;
      this.#token = null;
      const bytes = from(finish(token));
      return encoding === undefined ? bytes : encode(bytes, encoding);
    }
  }
  function createHash(algorithm, options) {
    if (typeof algorithm !== 'string') fail('ERR_INVALID_ARG_TYPE', 'Expected a hash name');
    const name = lower(algorithm);
    if (options === undefined) {
      if (name === 'sha256' || name === 'sha-256') return new Hash();
      if (wide && (name === 'sha1' || name === 'sha-1')) return new Hash('160');
      if (wide && (name === 'sha384' || name === 'sha-384')) return new Hash('384');
      if (wide && (name === 'sha512' || name === 'sha-512')) return new Hash('512');
    }
    fail('ERR_QAPLET_UNSUPPORTED', wide
      ? 'Only SHA-1, SHA-256, SHA-384 and SHA-512 without options are supported'
      : 'Only SHA-256 without options is supported');
  }
  return {createHash};
})
