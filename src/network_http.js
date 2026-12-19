// SPDX-License-Identifier: MIT
(function(net, tls, Buffer, URL, EventEmitter, compression) {
  'use strict';

  const HEADER_LIMIT = 16384, BODY_LIMIT = 16 * 1024 * 1024;
  const STREAM_LIMIT = 256 * 1024 * 1024, QUEUE_LIMIT = 1024 * 1024;
  const token = /^[!#$%&'*+.^_`|~0-9A-Za-z-]+$/;
  const invalidValue = /[^\t\x20-\x7e\x80-\xff]/;
  const defer = fn => Promise.resolve().then(fn);
  const timer = globalThis.setTimeout, clearTimer = globalThis.clearTimeout;

  function failure(message, code = 'ERR_HTTP_INVALID_RESPONSE') {
    return Object.assign(new Error(message), {code});
  }
  function check(ok, message = 'Invalid HTTP framing') {
    if (!ok) throw failure(message);
  }
  function limit(n, max, what) {
    if (!Number.isSafeInteger(n) || n < 0 || n > max)
      throw new RangeError('Invalid or excessive ' + what);
    return n;
  }
  function nameOf(key) {
    key = String(key);
    if (!token.test(key)) throw new TypeError('Invalid HTTP header name');
    return key.toLowerCase();
  }
  function valueOfHeader(value) {
    value = String(value);
    if (invalidValue.test(value)) throw new TypeError('Invalid HTTP header value');
    return value.replace(/^[ \t]+|[ \t]+$/g, '');
  }
  class Headers {
    #map = new Map();
    constructor(init = {}) {
      if (init[Symbol.iterator]) {
        for (const pair of init) {
          const fields = Array.from(pair);
          if (fields.length !== 2) throw new TypeError('Expected header pair');
          this.append(...fields);
        }
      } else {
        for (const [key, value] of Object.entries(init)) this.append(key, value);
      }
    }
    append(key, value) {
      key = nameOf(key);
      value = valueOfHeader(value);
      const old = this.#map.get(key);
      this.#map.set(key, old === undefined ? value : old + ', ' + value);
    }
    set(key, value) { this.#map.set(nameOf(key), valueOfHeader(value)); }
    get(key) { return this.#map.get(nameOf(key)) ?? null; }
    has(key) { return this.#map.has(nameOf(key)); }
    delete(key) { this.#map.delete(nameOf(key)); }
    *entries() {
      for (const key of Array.from(this.#map.keys()).sort()) yield [key, this.#map.get(key)];
    }
    *keys() { for (const [k] of this) yield k; }
    *values() { for (const [, v] of this) yield v; }
    [Symbol.iterator]() { return this.entries(); }
    forEach(fn, self) { for (const [k, v] of this) fn.call(self, v, k, this); }
  }

  function bytes(value, encoding) {
    if (typeof value === 'string') return Buffer.from(value, encoding);
    if (value instanceof ArrayBuffer) value = new Uint8Array(value);
    if (ArrayBuffer.isView(value))
      return Buffer.from(new Uint8Array(value.buffer, value.byteOffset, value.byteLength));
    throw new TypeError('Expected string or bytes');
  }
  function endpoint(input, base) {
    const url = new URL(input, base);
    if (!['http:', 'https:'].includes(url.protocol) || url.username || url.password)
      throw new TypeError('Expected HTTP(S) URL without credentials');
    url.hash = '';
    return url;
  }
  function methodOf(value) {
    const method = String(value).toUpperCase();
    if (!token.test(method) || ['CONNECT', 'TRACE', 'TRACK'].includes(method))
      throw new TypeError('Unsupported HTTP method');
    return method;
  }

  class IncomingMessage extends EventEmitter {
    constructor(socket) {
      super();
      this.socket = socket;
      this.httpVersion = '1.1';
      this.headers = Object.create(null);
      this.rawHeaders = [];
      this.trailers = Object.create(null);
      this.complete = false;
      this.aborted = false;
    }
    pause() { this.socket.pause(); return this; }
    resume() { this.socket.resume(); return this; }
    destroy(error) { this.req.destroy(error); return this; }
  }

  function field(target, line, raw) {
    const i = line.indexOf(':');
    check(i > 0, 'Malformed HTTP header');
    const name = line.slice(0, i), key = nameOf(name);
    const value = valueOfHeader(line.slice(i + 1));
    if (key === 'content-length' || key === 'transfer-encoding' || key === 'host')
      check(raw && !(key in target), 'Invalid or duplicate framing header');
    if (key === 'location') check(!(key in target), 'Ambiguous redirect');
    if (raw) raw.push(name, value);
    if (key === 'set-cookie') (target[key] ??= []).push(value);
    else target[key] = key in target ? target[key] + ', ' + value : value;
  }

  // Each line may span arbitrary socket reads. Never decode body bytes as text.
  function parser(req, headerLimit, bodyLimit) {
    let state = 'status', msg, line = '', cr = false, remaining = 0;
    let metadata = 0, total = 0, chunkLines = 0;
    function headersDone() {
      const h = msg.headers, status = msg.statusCode;
      const length = h['content-length'], coding = h['transfer-encoding'];
      check(length === undefined || /^\d+$/.test(length) && Number.isSafeInteger(+length));
      check(coding === undefined || length === undefined && /^chunked$/i.test(coding));
      if (status < 200 || status === 204) check(length === undefined && coding === undefined);
      if (status < 200) {
        check(status !== 101, 'HTTP upgrade unsupported');
        state = 'status';
        if (status === 100) req.emit('continue');
        req.emit('information', msg);
        return;
      }
      if (req.method === 'HEAD' || status === 204 || status === 304) state = 'done';
      else if (coding) state = 'size';
      else if (length !== undefined) {
        remaining = limit(+length, bodyLimit, 'response length');
        state = remaining ? 'fixed' : 'done';
      } else state = 'eof';
      req.res = msg;
      msg.req = req;
      req.emit('response', msg);
    }
    function acceptLine(s) {
      switch (state) {
        case 'status': {
          const match = /^HTTP\/1\.1 ([1-5]\d\d) ([^\r\n]*)$/.exec(s);
          check(match && !invalidValue.test(match[2]), 'Invalid HTTP/1.1 status line');
          msg = new IncomingMessage(req.socket);
          msg.statusCode = +match[1];
          msg.statusMessage = match[2];
          state = 'headers';
          break;
        }
        case 'headers':
          if (s) field(msg.headers, s, msg.rawHeaders);
          else headersDone();
          break;
        case 'size': {
          const size = /^([\da-f]+)(?:[ \t]*;[ \t]*[!#$%&'*+.^_`|~\w-]+(?:[ \t]*=[ \t]*(?:[!#$%&'*+.^_`|~\w-]+|"(?:[^"\\\x00-\x1f]|\\[ -~])*"))?)*$/i.exec(s);
          check(size, 'Invalid chunk size');
          remaining = limit(parseInt(size[1], 16), bodyLimit - total, 'chunk length');
          state = remaining ? 'chunk' : 'trailers';
          break;
        }
        case 'delimiter':
          check(!s);
          state = 'size';
          break;
        case 'trailers':
          if (s) field(msg.trailers, s);
          else state = 'done';
          break;
      }
    }
    return {
      push(data) {
        let i = 0;
        while (i < data.length && !req.destroyed) {
          check(state !== 'done', 'Unexpected bytes after HTTP response');
          if (state === 'fixed' || state === 'chunk' || state === 'eof') {
            const n = state === 'eof' ? data.length - i : Math.min(remaining, data.length - i);
            total = limit(total + n, bodyLimit, 'response body');
            if (state !== 'eof' && !(remaining -= n))
              state = state === 'chunk' ? 'delimiter' : 'done';
            msg.emit('data', data.subarray(i, i + n));
            i += n;
            continue;
          }
          if (state === 'size' || state === 'delimiter') {
            limit(++chunkLines, 1024 * 1024, 'chunk framing');
            limit(line.length, 1024, 'chunk line');
          } else limit(++metadata, headerLimit, 'response headers');
          const c = data[i++];
          if (cr) {
            check(c === 10, 'Expected LF');
            cr = false;
            const s = line;
            line = '';
            acceptLine(s);
          } else if (c === 13) cr = true;
          else {
            check(c !== 10, 'Expected CRLF');
            line += String.fromCharCode(c);
          }
        }
        if (state === 'done' && !req.destroyed) req._complete();
      },
      end() {
        check(state === 'eof', 'Premature end of HTTP response');
        req._complete();
      }
    };
  }

  function optionsFor(protocol, input, opts) {
    let url;
    if (typeof input === 'string' || input instanceof URL) url = endpoint(input);
    else opts = {...input, ...opts};
    const o = {...opts};
    if ((url && url.protocol !== protocol) || (o.protocol && o.protocol !== protocol))
      throw new TypeError('Protocol mismatch');
    if (o.rejectUnauthorized === false) throw new TypeError('TLS verification required');
    const secure = protocol === 'https:';
    const host = String(o.hostname ?? o.host ?? url?.hostname ?? 'localhost').replace(/^\[(.*)\]$/, '$1');
    if (!host || /[\s\x00-\x1f\x7f/@?#\\]/.test(host)) throw new TypeError('Invalid host');
    const port = limit(Number(o.port ?? (url?.port || (secure ? 443 : 80))), 65535, 'port');
    const path = String(o.path ?? (url ? url.pathname + url.search : '/'));
    if (!port || !/^\/[^\x00-\x20\x7f-\uffff#]*$/.test(path)) throw new TypeError('Invalid HTTP target');
    const authority = host.includes(':') ? '[' + host + ']' : host;
    const headers = new Headers(o.headers);
    if (!headers.has('host')) headers.set('host', authority + (port === (secure ? 443 : 80) ? '' : ':' + port));
    return {...o, secure, host, port, path, headers, method: methodOf(o.method ?? 'GET')};
  }

  class ClientRequest extends EventEmitter {
    constructor(o, callback) {
      super();
      this._options = o;
      this.method = o.method;
      this.path = o.path;
      this._headers = o.headers;
      this._responseLimit = limit(o.maxBodySize ?? BODY_LIMIT, STREAM_LIMIT, 'body limit');
      this._limit = Math.min(this._responseLimit, BODY_LIMIT);
      this._headerLimit = limit(o.maxHeaderSize ?? HEADER_LIMIT, HEADER_LIMIT, 'header limit');
      this._queue = [];
      this._written = 0;
      this._queued = 0;
      this.destroyed = this.headersSent = this.writableEnded = false;
      this.setTimeout(o.timeout ?? 0);
      if (callback) this.once('response', callback);
      this._abort = () => {
        const e = failure('Request aborted', 'ABORT_ERR');
        e.name = 'AbortError';
        e.cause = o.signal?.reason;
        this.destroy(e);
      };
      if (o.signal?.aborted) defer(this._abort);
      else o.signal?.addEventListener('abort', this._abort, {once: true});
    }
    getHeader(k) { return this._headers.get(k) ?? undefined; }
    getHeaders() { return Object.assign(Object.create(null), Object.fromEntries(this._headers)); }
    hasHeader(k) { return this._headers.has(k); }
    setHeader(k, v) {
      if (this.headersSent) throw failure('Headers sent', 'ERR_HTTP_HEADERS_SENT');
      this._headers.set(k, v);
      return this;
    }
    removeHeader(k) {
      if (this.headersSent) throw failure('Headers sent', 'ERR_HTTP_HEADERS_SENT');
      this._headers.delete(k);
    }
    setTimeout(ms, fn) {
      this._timeout = limit(ms, 2147483647, 'timeout');
      if (fn) this.once('timeout', fn);
      if (this.headersSent && !this.destroyed) this._arm();
      return this;
    }
    _arm() {
      if (this._timer != null) clearTimer(this._timer);
      if (this._timeout && timer && clearTimer)
        this._timer = timer(() => this._fail(failure('HTTP timeout', 'ETIMEDOUT')), this._timeout);
    }
    _start(finalSize) {
      const h = this._headers;
      const size = h.get('content-length'), coding = h.get('transfer-encoding');
      check(size === null || /^\d+$/.test(size) && +size <= this._limit);
      check(coding === null || size === null && /^chunked$/i.test(coding));
      this._chunked = coding !== null || size === null && finalSize === undefined;
      if (this._chunked) h.set('transfer-encoding', 'chunked');
      else if (size === null && (finalSize || ['POST', 'PUT', 'PATCH'].includes(this.method)))
        h.set('content-length', finalSize);
      this._length = size === null ? finalSize : +size;
      h.set('connection', 'close');
      let head = this.method + ' ' + this.path + ' HTTP/1.1\r\n';
      for (const [key, value] of h) head += key + ': ' + value + '\r\n';
      limit(head.length + 2, this._headerLimit, 'request headers');
      this.headersSent = true;
      this._queue.push(Buffer.from(head + '\r\n', 'latin1'));
      defer(() => {
        if (this.destroyed) return;
        try { this._connect(); } catch (e) { this._fail(e); }
      });
    }
    _connect() {
      const {host, port, signal, secure, ca, servername} = this._options;
      const config = {host, port, signal, timeout: this._timeout};
      if (secure) Object.assign(config, {ca, servername: servername ?? host});
      const reader = parser(this, this._headerLimit, this._responseLimit);
      this._arm();
      const socket = this.socket = (secure ? tls : net).connect(config, () => {
        this._ready = true;
        this._flush();
      });
      socket.on('error', e => this._fail(e));
      socket.on('timeout', () => this._fail(failure('HTTP timeout', 'ETIMEDOUT')));
      socket.on('drain', () => {
        this._blocked = false;
        this._flush();
      });
      socket.on('data', data => {
        if (this.destroyed) return;
        try { this._arm(); reader.push(data); } catch (e) { this._fail(e); }
      });
      socket.on('end', () => {
        if (this.destroyed) return;
        try { reader.end(); } catch (e) { this._fail(e); }
      });
      socket.on('close', () => {
        if (!this.destroyed) this._fail(failure('Premature socket close', 'ECONNRESET'));
      });
      this.emit('socket', socket);
    }
    _flush() {
      if (!this._ready || this._blocked || this.destroyed) return;
      try {
        while (this._queue.length) {
          const chunk = this._queue.shift();
          if (!this.socket.write(chunk)) {
            this._blocked = true;
            return;
          }
        }
        this._queued = 0;
        if (this._needDrain) {
          this._needDrain = false;
          this.emit('drain');
        }
        if (this.writableEnded && !this.writableFinished) {
          this.writableFinished = true;
          this.emit('finish');
        }
      } catch (e) { this._fail(e); }
    }
    _send(data, last) {
      if (this.destroyed || this.writableEnded) throw failure('Request closed', 'ERR_STREAM_WRITE_AFTER_END');
      const n = limit(this._written + data.length, this._limit, 'request body');
      if (!this.headersSent) this._start(last ? n : undefined);
      if (this._length !== undefined && (n > this._length || last && n !== this._length)) {
        this.destroy(failure('Content-Length mismatch', 'ERR_HTTP_CONTENT_LENGTH_MISMATCH'));
        return false;
      }
      limit(this._queue.length, 32768, 'pending request chunks');
      this._written = n;
      this._queued += data.length;
      if (data.length) {
        if (this._chunked) this._queue.push(Buffer.from(data.length.toString(16) + '\r\n'));
        for (let offset = 0; offset < data.length; offset += 32768)
          this._queue.push(data.subarray(offset, offset + 32768));
        if (this._chunked) this._queue.push(Buffer.from('\r\n'));
      }
      if (last && this._chunked) this._queue.push(Buffer.from('0\r\n\r\n'));
      this.writableEnded = last;
      this._flush();
      if (this._blocked || this._queued >= 65536) this._needDrain = true;
      return !this._needDrain;
    }
    write(data, encoding, fn) {
      if (typeof encoding === 'function') { fn = encoding; encoding = undefined; }
      const ok = this._send(bytes(data, encoding), false);
      if (fn) defer(fn);
      return ok;
    }
    end(data, encoding, fn) {
      if (typeof data === 'function') { fn = data; data = undefined; }
      if (typeof encoding === 'function') { fn = encoding; encoding = undefined; }
      if (fn) this.once('finish', fn);
      this._send(data == null ? Buffer.alloc(0) : bytes(data, encoding), true);
      return this;
    }
    _stop() {
      this.destroyed = true;
      this._queue.length = 0;
      if (this._timer != null) clearTimer(this._timer);
      this._options.signal?.removeEventListener('abort', this._abort);
      this.socket?.destroy();
    }
    _complete() {
      this.res.complete = true;
      this._stop();
      this.res.emit('end');
      this.res.emit('close');
      this.emit('close');
    }
    _fail(e) {
      if (this.destroyed) return;
      this._stop();
      this._closed(e);
    }
    _closed(e) {
      if (e?.code === 'ETIMEDOUT') this.emit('timeout');
      if (this.res) {
        this.res.aborted = true;
        this.res.emit('aborted');
        if (e && this.res.listenerCount('error')) this.res.emit('error', e);
        else if (e) this.emit('error', e);
        this.res.emit('close');
      } else if (e) this.emit('error', e);
      this.emit('close');
    }
    destroy(error) {
      if (!this.destroyed) {
        this._stop();
        defer(() => this._closed(error));
      }
      return this;
    }
    abort() { this.emit('abort'); return this.destroy(); }
  }

  function client(protocol) {
    function request(input, options, callback) {
      if (typeof options === 'function') { callback = options; options = undefined; }
      return new ClientRequest(optionsFor(protocol, input, options), callback);
    }
    function get(...args) { return request(...args).end(); }
    return {request, get, ClientRequest, IncomingMessage, maxHeaderSize: HEADER_LIMIT};
  }
  const http = client('http:'), https = client('https:');

  // Hold at most one socket read beyond the high water mark. Codec output
  // from that read is additionally bounded by maxOutputBytes.
  class BodyStream {
    constructor(source) {
      this.source = source;
      this.queue = [];
      this.pending = [];
      this.buffered = 0;
      this.locked = this.used = this.done = false;
    }
    push(chunk) {
      if (this.done || !chunk.length) return;
      if (this.pending.length) this.pending.shift().resolve({value: chunk, done: false});
      else {
        if (this.source) {
          limit(this.buffered + chunk.length, QUEUE_LIMIT, 'queued response bytes');
          limit(this.queue.length + 1, 8192, 'queued response chunks');
        }
        this.queue.push(chunk);
        this.buffered += chunk.length;
        if (this.buffered >= 65536 && !this.paused && this.source) {
          this.paused = true;
          this.source.pause();
        }
      }
    }
    finish(error) {
      if (this.done) return;
      this.done = true;
      this.error = error;
      if (error) this.queue.length = 0;
      for (const {resolve, reject} of this.pending)
        if (error) reject(error);
        else resolve({done: true, value: undefined});
      this.pending.length = 0;
      this.source = null;
    }
    async _read() {
      this.used = true;
      if (this.error) throw this.error;
      if (this.queue.length) {
        const value = this.queue.shift();
        this.buffered -= value.length;
        if (this.paused && this.buffered < 32768 && this.source) {
          this.paused = false;
          this.source.resume();
        }
        return {done: false, value};
      }
      if (this.done) return {done: true, value: undefined};
      return new Promise((resolve, reject) => this.pending.push({resolve, reject}));
    }
    async _cancel() {
      this.used = true;
      this.queue.length = 0;
      this.source?.destroy();
      this.finish();
    }
    async cancel() {
      if (this.locked) throw new TypeError('Body locked');
      return this._cancel();
    }
    getReader() {
      if (this.locked) throw new TypeError('Body locked');
      this.locked = true;
      let released = false;
      const active = () => { if (released) throw new TypeError('Reader released'); };
      return {
        read: async () => { active(); return this._read(); },
        cancel: async () => { active(); return this._cancel(); },
        releaseLock: () => {
          active();
          if (this.pending.length) throw new TypeError('Read pending');
          released = true;
          this.locked = false;
        }
      };
    }
    async *[Symbol.asyncIterator]() {
      const reader = this.getReader();
      try {
        for (;;) {
          const {done, value} = await reader.read();
          if (done) return;
          yield value;
        }
      } finally {
        if (!this.done) await reader.cancel();
        reader.releaseLock();
      }
    }
  }

  class Body {
    constructor(input, headers) {
      this.headers = new Headers(headers);
      this.body = null;
      if (input instanceof BodyStream) this.body = input;
      else if (input != null) {
        const data = bytes(input);
        limit(data.length, BODY_LIMIT, 'body');
        if (typeof input === 'string' && !this.headers.has('content-type'))
          this.headers.set('content-type', 'text/plain;charset=UTF-8');
        this.body = new BodyStream();
        this.body.push(data);
        this.body.finish();
      }
    }
    get bodyUsed() { return !!this.body?.used; }
    async _consume() {
      if (!this.body) return Buffer.alloc(0);
      if (this.bodyUsed || this.body.locked) throw new TypeError('Body already used');
      const parts = [];
      let total = 0, block, used = 0;
      for await (const chunk of this.body) {
        total = limit(total + chunk.length, BODY_LIMIT, 'read-all body');
        // Pack small fragments so retained storage scales with bytes, not chunk count.
        for (let i = 0; i < chunk.length;) {
          if (!block || used === block.length) {
            block = Buffer.alloc(32768);
            parts.push(block);
            used = 0;
          }
          const n = Math.min(block.length - used, chunk.length - i);
          block.set(chunk.subarray(i, i + n), used);
          used += n;
          i += n;
        }
      }
      return Buffer.concat(parts, total);
    }
    async arrayBuffer() {
      const data = await this._consume();
      return data.buffer.slice(data.byteOffset, data.byteOffset + data.length);
    }
    async text() { return (await this._consume()).toString('utf8').replace(/^\ufeff/, ''); }
    async json() { return JSON.parse(await this.text()); }
  }

  class Request extends Body {
    constructor(input, init = {}) {
      const old = input instanceof Request ? input : undefined;
      if (old && init.body === undefined && (old.bodyUsed || old.body?.locked))
        throw new TypeError('Request body already used');
      super(init.body === undefined ? old?.body : init.body, init.headers ?? old?.headers);
      this.url = endpoint(old ? old.url : input).href;
      this.method = methodOf(init.method ?? old?.method ?? 'GET');
      if (this.body && ['GET', 'HEAD'].includes(this.method)) throw new TypeError('Unexpected request body');
      this.redirect = init.redirect ?? old?.redirect ?? 'follow';
      if (!['follow', 'manual', 'error'].includes(this.redirect)) throw new TypeError('Invalid redirect mode');
      for (const key of ['signal', 'timeout', 'ca', 'maxBodySize', 'maxHeaderSize', 'maxRedirects'])
        this[key] = init[key] ?? old?.[key];
      if (init.rejectUnauthorized === false) throw new TypeError('TLS verification required');
    }
  }

  const emptyStatus = status => [204, 205, 304].includes(status);
  class Response extends Body {
    constructor(body = null, init = {}) {
      super(body, init.headers);
      this.status = init.status ?? 200;
      if (!Number.isInteger(this.status) || this.status < 200 || this.status > 599)
        throw new RangeError('Invalid status');
      if (this.body && emptyStatus(this.status)) throw new TypeError('Unexpected response body');
      this.statusText = String(init.statusText ?? '');
      if (invalidValue.test(this.statusText)) throw new TypeError('Invalid status text');
      this.url = init.url ?? '';
      this.redirected = !!init.redirected;
    }
    get ok() { return this.status >= 200 && this.status <= 299; }
  }

  function receive(msg, request, url, redirected) {
    const status = msg.statusCode;
    const noBody = msg.req.method === 'HEAD' || emptyStatus(status);
    const body = noBody ? null : new BodyStream(msg);
    const encoding = msg.headers['content-encoding'];
    let codec;
    if (body && encoding && !/^identity$/i.test(encoding)) {
      if (!/^gzip$/i.test(encoding) || !compression?.createCodec)
        throw new TypeError('Unsupported content encoding');
      codec = compression.createCodec('gunzip', {
        signal: request.signal, maxOutputBytes: request.maxBodySize ?? BODY_LIMIT
      });
    }
    const emit = chunk => body?.push(chunk);
    msg.on('data', chunk => {
      if (codec) codec.process(chunk, emit);
      else emit(chunk);
    });
    msg.on('end', () => {
      try { codec?.finish(emit); body?.finish(); }
      catch (error) { body?.finish(error); }
    });
    msg.on('error', error => body?.finish(error));
    msg.on('close', () => codec?.close());
    return new Response(body, {
      status, statusText: msg.statusMessage, headers: msg.headers, url: url.href, redirected
    });
  }

  async function fetch(input, init) {
    const request = new Request(input, init);
    const {headers, signal, timeout, ca, maxBodySize, maxHeaderSize} = request;
    const max = limit(request.maxRedirects ?? 20, 20, 'redirect limit');
    let url = endpoint(request.url), method = request.method;
    let data = request.body ? await request._consume() : null;
    for (const key of ['host', 'connection', 'transfer-encoding', 'content-length', 'upgrade'])
      headers.delete(key);
    if (!headers.has('accept-encoding'))
      headers.set('accept-encoding', compression?.createCodec ? 'gzip' : 'identity');

    for (let count = 0; ; count++) {
      if (signal?.aborted) throw signal.reason ?? failure('Request aborted', 'ABORT_ERR');
      const response = await new Promise((resolve, reject) => {
        const transport = url.protocol === 'https:' ? https : http;
        const req = transport.request(url, {method, headers, signal, timeout, ca, maxBodySize, maxHeaderSize});
        req.on('error', reject);
        req.once('response', msg => {
          try {
            const status = msg.statusCode, location = msg.headers.location;
            if (![301, 302, 303, 307, 308].includes(status) ||
                location === undefined || request.redirect === 'manual') {
              resolve(receive(msg, request, url, count !== 0));
              return;
            }
            if (request.redirect === 'error' || count >= max) throw new TypeError('Redirect disallowed or limit exceeded');
            const next = endpoint(location, url.href);
            if (url.protocol === 'https:' && next.protocol !== 'https:')
              throw new TypeError('HTTPS downgrade refused');
            if (url.origin !== next.origin) {
              for (const key of ['authorization', 'cookie', 'cookie2', 'proxy-authorization'])
                headers.delete(key);
            }
            if ((status === 303 && method !== 'HEAD') ||
                ((status === 301 || status === 302) && method === 'POST')) {
              method = 'GET';
              data = null;
              for (const key of ['content-type', 'content-encoding', 'content-language', 'content-location'])
                headers.delete(key);
            }
            req.destroy();
            url = next;
            resolve(null);
          } catch (error) { req.destroy(); reject(error); }
        });
        try { req.end(data); }
        catch (error) { req.destroy(); reject(error); }
      });
      if (response) return response;
    }
  }

  return {http, https, fetch, Headers, Request, Response};
})
