// SPDX-License-Identifier: MIT
(function(net, tls, Buffer, URL, EventEmitter, compression, renewIdle, ownedListeners) {
  'use strict';

  const {observeAbort, snapshotCA} = renewIdle;
  const {remove: removeOwned} = ownedListeners;
  const HEADER_LIMIT = 16384, BODY_LIMIT = 16 * 1024 * 1024;
  const STREAM_LIMIT = 256 * 1024 * 1024, QUEUE_LIMIT = 1024 * 1024;
  const token = /^[!#$%&'*+.^_`|~0-9A-Za-z-]+$/;
  const invalidValue = /[^\t\x20-\x7e\x80-\xff]/;
  const defer = fn => Promise.resolve().then(fn);
  const now = performance.now.bind(performance);
  const timer = globalThis.setTimeout, clearTimer = globalThis.clearTimeout;

  function failure(message, code = 'ERR_HTTP_INVALID_RESPONSE') {
    return Object.assign(new Error(message), {code});
  }
  // A caller-defined getter may throw. Always retire the underlying operation
  // and settle pending readers, preserving the thrown value as the reason.
  function abortReason(signal) {
    try { return signal?.reason; }
    catch (error) { return error; }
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
  const serverMethods = ['DELETE', 'GET', 'HEAD', 'PATCH', 'POST', 'PUT'];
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
      this.upgrade = false;
      this.aborted = false;
    }
    pause() {
      if (this.req && !this.req.destroyed && !this._paused) {
        this._paused = true;
        this.socket.pause();
      }
      return this;
    }
    resume() {
      if (this._paused && !this.req.destroyed) {
        this._paused = false;
        try {
          const done = this.req._reader.resume();
          // Keep a complete response paused until the request can release
          // the socket. Both pool admission and shutdown resume reads.
          if (!done && !this._paused && !this.req.destroyed) this.socket.resume();
        } catch (e) { this.req._fail(e); }
      }
      return this;
    }
    destroy(error) {
      if (this.req) this.req.destroy(error);
      else if (this.upgrade) this.socket.destroy(error);
      return this;
    }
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

  function wantsUpgrade(connection, protocol) {
    return !!protocol && /(?:^|,)[ \t]*upgrade[ \t]*(?:,|$)/i.test(connection || '');
  }

  // Each line may span arbitrary socket reads. Never decode body bytes as text.
  function parser(req, headerLimit, bodyLimit, complete, server) {
    let state = 'status', msg, line = '', cr = false, remaining = 0;
    let unread;
    let metadata = 0, total = 0, chunkLines = 0;
    function headersDone() {
      const h = msg.headers, status = msg.statusCode;
      const length = h['content-length'], coding = h['transfer-encoding'];
      check(length === undefined || /^\d+$/.test(length) && Number.isSafeInteger(+length));
      check(coding === undefined || length === undefined && /^chunked$/i.test(coding));
      if (server) {
        check(h.host && !h.expect, 'Expected HTTP/1.1 host without expectation');
        remaining = length === undefined ? 0 : limit(+length, bodyLimit, 'request length');
        if (wantsUpgrade(h.connection, h.upgrade) && server.listenerCount('upgrade')) {
          state = 'upgrade';
          return;
        }
        state = coding ? 'size' : remaining ? 'fixed' : 'done';
        msg.req = req;
        req.begin(msg);
        return;
      }
      if (status < 200 || status === 204) check(length === undefined && coding === undefined);
      if (status < 200) {
        if (status === 101) {
          check(wantsUpgrade(h.connection, h.upgrade), 'Invalid HTTP upgrade response');
          state = 'upgrade';
          return;
        }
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
          if (server) {
            const request = /^([A-Z]+) (\/[\x21-\x7e]*) HTTP\/1\.1$/.exec(s);
            check(request && serverMethods.includes(request[1]) && !request[2].includes('#'), 'Invalid request line');
            msg = new IncomingMessage(req.socket);
            msg.method = request[1];
            msg.url = request[2];
            state = 'headers';
            break;
          }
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
        req._checkDeadline();
        check(!unread, 'Unexpected data while paused');
        let i = 0;
        while (i < data.length && !req.destroyed && !msg?._paused) {
          check(state !== 'done', 'Unexpected bytes after HTTP response');
          if (state === 'fixed' || state === 'chunk' || state === 'eof') {
            const n = state === 'eof' ? data.length - i : Math.min(remaining, data.length - i);
            total = limit(total + n, bodyLimit, 'response body');
            if (state !== 'eof' && !(remaining -= n))
              state = state === 'chunk' ? 'delimiter' : 'done';
            msg.emit('data', i === 0 && n === data.length ? data : data.subarray(i, i + n));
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
            if (state === 'upgrade') {
              // Hand off the rest of this owned read verbatim, even when empty.
              msg.complete = msg.upgrade = true;
              return {message: msg, head: data.subarray(i)};
            }
          } else if (c === 13) cr = true;
          else {
            check(c !== 10, 'Expected CRLF');
            line += String.fromCharCode(c);
          }
        }
        if (req.destroyed) return;
        if (msg?._paused) {
          // Keep only the tail of this read, including an empty tail at end.
          limit(data.length - i, 65536, 'paused response bytes');
          unread = data.subarray(i);
        } else if (state === 'done') complete();
      },
      resume() {
        if (!unread) return !server && state === 'done';
        const data = unread;
        unread = undefined;
        this.push(data);
        if (req._eof && !req.destroyed) this.end();
        return !server && state === 'done';
      },
      end() {
        req._checkDeadline();
        if (unread || (!server && state === 'done')) return;
        check(state === 'eof', 'Premature end of HTTP response');
        complete();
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

  // Remove just the transport handlers HTTP owns. A removeListener hook
  // may throw after retirement. Still retire the remaining registrations.
  function retireAll(items, release) {
    let failed = false, first;
    for (const item of items) {
      try { release(item); }
      catch (err) { if (!failed) { failed = true; first = err; } }
    }
    if (failed) throw first;
  }
  function detach(socket, handlers) {
    retireAll(handlers, ([event, slot]) => removeOwned(socket, event, slot));
  }
  function attach(socket, handlers, owns) {
    // A hook can subscribe the same function while registration is pending.
    // Expose only the already published prefix to reentrant detach().
    const pending = handlers.slice();
    handlers.length = 0;
    for (const pair of pending) {
      const [event, fn] = pair;
      const slot = ownedListeners.add(socket, event, fn, owns);
      if (!slot) return false;
      pair[1] = slot;
      handlers.push(pair);
      renewIdle.attached(socket, event);
      if (!owns()) return false;
    }
    return true;
  }

  // Let TLS send close_notify, but don't wait indefinitely for peer EOF.
  function endSocket(socket) {
    if (socket.destroyed) return;
    let fallback, errorSlot;
    const destroy = () => socket.destroy();
    try {
      fallback = timer(destroy, 1000);
      renewIdle.onRetire(socket, () => {
        clearTimer(fallback);
        removeOwned(socket, 'error', errorSlot);
      });
      errorSlot = ownedListeners.add(socket, 'error', destroy, () => !socket.destroyed);
      if (!errorSlot) return;
      socket.end();
      socket.resume();
    } catch {
      if (fallback != null) clearTimer(fallback);
      socket.destroy();
    }
  }

  // Explicit opt-in only. Never reuse across origins, TLS identities or CA sets.
  // No pipelining. An idle peer that sends any bytes is retired.
  let checkout, admit;
  class Agent {
    static {
      checkout = (agent, key) => agent.#take(key);
      admit = (agent, key, socket) => agent.#release(key, socket);
    }
    #idle = [];
    #limit;
    constructor({keepAlive = false, maxFreeSockets = 2} = {}) {
      this.#limit = keepAlive ? limit(maxFreeSockets, 8, 'idle sockets') : 0;
    }
    #take(key) {
      const entry = this.#idle.find(item => item.ready && item.key === key && !item.socket.destroyed);
      if (!entry) return;
      try { entry.detach(); }
      catch (err) { entry.socket.destroy(); throw err; }
      try {
        if (renewIdle(entry.socket)) return entry.socket;
      } catch { /* Retire an unusable lease and let connect establish a fresh one. */ }
      entry.socket.destroy();
    }
    #release(key, socket) {
      if (socket.destroyed || this.#idle.length >= this.#limit) return endSocket(socket);
      const evict = () => socket.destroy();
      const retire = () => { try { release(); } finally { endSocket(socket); } };
      const handlers = [['end', retire], ['data', evict], ['error', evict]];
      let lease, untrack;
      const release = () => {
        if (!untrack) return;
        untrack();
        untrack = undefined;
        if (lease != null) clearTimer(lease);
        const index = this.#idle.findIndex(item => item.socket === socket);
        if (index !== -1) this.#idle.splice(index, 1);
        detach(socket, handlers);
      };
      try {
        untrack = renewIdle.onRetire(socket, release);
        lease = timer(retire, 1000);
        // destroy() must see pending leases, but checkout must not use them.
        const entry = {key, socket, detach: release, ready: false};
        this.#idle.push(entry);
        if (!attach(socket, handlers, () => untrack)) return;
        entry.ready = true;
        socket.resume();
      } catch {
        try { release(); } finally { socket.destroy(); }
      }
    }
    destroy() {
      retireAll(this.#idle.splice(0), item => {
        try { item.detach(); } finally { item.socket.destroy(); }
      });
    }
  }

  class ClientRequest extends EventEmitter {
    #pool;
    #handlers;
    #finishRegistration;
    #untrack;
    #key;
    #socket;
    #stopped = false;
    #upgrading = false;
    #unlisten;
    get socket() { return this.#socket; }
    get writable() { return !this.destroyed && !this.writableEnded; }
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
      this._pending = new Set();
      this._written = 0;
      this._queued = 0;
      this.destroyed = this.headersSent = this.writableEnded = false;
      this.setTimeout(o.timeout ?? 0);
      // Pooled HTTPS still requires a caller-supplied PEM string.
      if (o.secure && !(o.agent instanceof Agent)) o.ca = snapshotCA(o.ca, true);
      if (callback) this.once('response', callback);
      const {signal} = o;
      if (signal != null) this.#unlisten = observeAbort(signal, () => {
        const e = failure('Request aborted', 'ABORT_ERR');
        e.name = 'AbortError';
        e.cause = abortReason(signal);
        this.destroy(e);
      });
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
      if (this.headersSent && !this.destroyed) {
        this._deadline = ms ? now() + ms : undefined;
        this._arm();
      }
      return this;
    }
    _checkDeadline() {
      if (this._deadline === undefined) return 0;
      const remaining = Math.ceil(this._deadline - now());
      if (remaining <= 0) throw failure('HTTP timeout', 'ETIMEDOUT');
      return remaining;
    }
    _arm() {
      if (this._timer != null) clearTimer(this._timer);
      const remaining = this._checkDeadline();
      if (remaining && timer && clearTimer)
        this._timer = timer(() => {
          if (this.destroyed) return;
          try { this._arm(); } catch (e) { this._fail(e); }
        }, remaining);
      return remaining;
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
      this.#pool = this._options.agent instanceof Agent ? this._options.agent : null;
      this.#upgrading = wantsUpgrade(h.get('connection'), h.get('upgrade'));
      if (!this.#upgrading) h.set('connection', this.#pool ? 'keep-alive' : 'close');
      let head = this.method + ' ' + this.path + ' HTTP/1.1\r\n';
      for (const [key, value] of h) head += key + ': ' + value + '\r\n';
      limit(head.length + 2, this._headerLimit, 'request headers');
      if (this._timeout) this._deadline ??= now() + this._timeout;
      this.headersSent = true;
      this._queue.push({chunk: Buffer.from(head + '\r\n', 'latin1')});
      defer(() => {
        if (this.destroyed) return;
        try { this.#connect(); } catch (e) { this._fail(e); }
      });
    }
    #connect() {
      if (this.#stopped || this.#socket) return;
      const {host, port, secure, ca, servername} = this._options;
      this._arm();
      // The HTTP deadline is armed above. A short handshake timeout must
      // not become the transport's idle limit after ownership changes.
      const timeout = this.#upgrading ? Math.max(this._timeout, 30000) : this._timeout || 30000;
      const config = {host, port, timeout};
      if (secure) Object.assign(config, {ca, servername: servername ?? host});
      this._reader = parser(this, this._headerLimit, this._responseLimit, () => this.#complete());
      if (this.#pool && secure && typeof ca !== 'string') throw new TypeError('Agent requires PEM string');
      this.#key = this.#pool && JSON.stringify([secure, host, port, config.servername, config.ca, config.timeout]);
      const idle = this.#pool && checkout(this.#pool, this.#key);
      // Pool cleanup emits removeListener before the socket is ours.
      if (this.#stopped) return idle?.destroy();
      this.reusedSocket = !!idle;
      const socket = this.#socket = idle || (secure ? tls : net).connect(config);
      const connected = secure ? 'secureConnect' : 'connect';
      const ready = () => {
        if (this.#stopped || this._ready) return;
        this._ready = true;
        if (!idle) {
          const [, slot] = handlers.shift();
          try { removeOwned(socket, connected, slot); }
          catch (error) { this._fail(error); return; }
        }
        this._flush();
      };
      const handlers = this.#handlers = idle ? [] : [[connected, ready]];
      const listen = (event, fn) => handlers.push([event, fn]);
      // Register cleanup before the first public listener can hit quota.
      // Keep drains and late errors until retirement or explicit handoff.
      this.#untrack = renewIdle.onRetire(socket, () => this.#detach());
      listen('close', () => {
        if (!this.destroyed) this._fail(failure('Premature socket close', 'ECONNRESET'));
      });
      listen('error', e => this._fail(e));
      listen('timeout', () => this._fail(failure('HTTP timeout', 'ETIMEDOUT')));
      listen('drain', () => {
        this._blocked = false;
        if (this.destroyed) this._finish();
        else this._flush();
      });
      listen('data', data => {
        if (this.destroyed) return;
        let upgrade;
        try {
          upgrade = this._reader.push(data);
          if (upgrade) {
            check(this.#upgrading, 'Unsolicited HTTP upgrade');
            check(this.writableFinished, 'Upgrade before request flushed');
          }
        } catch (e) { this._fail(e); return; }
        if (upgrade) this.#upgrade(upgrade);
      });
      listen('end', () => {
        if (this.destroyed) return;
        this._eof = true;
        try { this._reader.end(); } catch (e) { this._fail(e); }
      });
      if (!attach(socket, handlers, () => !this.#stopped && handlers === this.#handlers)) return;
      this.emit('socket', socket);
      if (idle) ready();
    }
    _flush() {
      if (!this._ready || this._blocked || this.destroyed) return;
      try {
        while (this._queue.length) {
          this._checkDeadline();
          const {chunk, callback, final} = this._queue[0];
          const receipt = callback || final ? error => {
            if (!this._pending.has(receipt)) return;
            if (error) {
              if (this.destroyed) this._failWrites(error);
              else this._fail(error);
              return;
            }
            this._pending.delete(receipt);
            if (callback) callback();
            this._finish();
          } : undefined;
          const ok = this.#socket.write(chunk, receipt);
          if (receipt) {
            receipt.callback = callback;
            this._pending.add(receipt);
          }
          this._queue.shift();
          if (!ok) {
            this._blocked = true;
            return;
          }
        }
        this._queued = 0;
        if (this._needDrain) {
          this._needDrain = false;
          this.emit('drain');
        }
      } catch (e) { this._fail(e); return; }
      this._finish();
    }
    _finish() {
      // A synchronous drain during newListener must wait for publication.
      if (this.#finishRegistration && !this.#finishRegistration.slot) return;
      if (!this.writableEnded || this.writableFinished || this._writeError ||
          this._queue.length || this._pending.size || this._blocked) return;
      const entry = this.#finishRegistration;
      if (entry?.responseReady) {
        try { this._checkDeadline(); }
        catch (err) { this._fail(err); return; }
      }
      this.writableFinished = true;
      this.#finishRegistration = undefined;
      try { this.emit('finish'); }
      catch (err) {
        // An earlier observer can interrupt dispatch before our once slot.
        try { if (entry) this.#rejectFinish(entry, err); }
        finally { this._fail(err); }
        return;
      }
      // The last write receipt can itself run before the native drain.
      // Only finish, after both barriers, can release a deferred response.
      if (entry?.responseReady && !this.#stopped) {
        try { this._checkDeadline(); }
        catch (err) { this._fail(err); return; }
        this.#deliverResponse();
      }
    }
    _send(data, last, callback) {
      if (this.destroyed || this.writableEnded) throw failure('Request closed', 'ERR_STREAM_WRITE_AFTER_END');
      if (callback !== undefined && typeof callback !== 'function') throw new TypeError('Invalid callback');
      const n = limit(this._written + data.length, this._limit, 'request body');
      const chunked = this.headersSent ? this._chunked :
        this.hasHeader('transfer-encoding') || !last && !this.hasHeader('content-length');
      // Reserve the entire write, including its framing, before changing request state.
      const pieces = Math.ceil(data.length / 32768) + (data.length && chunked ? 2 : 0) +
        (last && chunked ? 1 : 0) + (!data.length && !last && callback ? 1 : 0);
      limit(this._queue.length + (this.headersSent ? 0 : 1) + pieces, 32768, 'pending request chunks');
      if (!this.headersSent) this._start(last ? n : undefined);
      if (this._length !== undefined && (n > this._length || last && n !== this._length)) {
        const error = failure('Content-Length mismatch', 'ERR_HTTP_CONTENT_LENGTH_MISMATCH');
        this.destroy(error);
        if (callback) defer(() => callback(error));
        return false;
      }
      this._written = n;
      this._queued += data.length;
      if (data.length) {
        if (chunked) this._queue.push({chunk: Buffer.from(data.length.toString(16) + '\r\n')});
        for (let offset = 0; offset < data.length; offset += 32768)
          this._queue.push({chunk: data.subarray(offset, offset + 32768)});
        if (chunked) this._queue.push({chunk: Buffer.from('\r\n')});
      } else if (!last && callback) this._queue.push({chunk: data});
      if (last && chunked) this._queue.push({chunk: Buffer.from('0\r\n\r\n')});
      const tail = this._queue[this._queue.length - 1];
      // A later end() may add no bytes to a fixed-length request.
      if (tail && (last || n === this._length)) tail.final = true;
      // Commit the end before newListener can reenter end(), write() or
      // destroy(). Keep the callback and its registration in one record.
      this.writableEnded = last;
      if (last && callback) {
        const entry = this.#finishRegistration = {callback, slot:undefined, responseReady:false};
        try {
          entry.slot = ownedListeners.add(this, 'finish', callback,
            () => !this.#stopped && this.#finishRegistration === entry, true);
        } catch (err) {
          this.#finishRegistration = undefined;
          this.destroy();
          throw err;
        }
        if (this.#stopped) return false;
      } else if (callback) tail.callback = callback;
      this._flush();
      if (this._blocked || this._queued >= 65536 || this._queue.length >= 2048) this._needDrain = true;
      return !this._needDrain;
    }
    write(data, encoding, fn) {
      if (typeof encoding === 'function') { fn = encoding; encoding = undefined; }
      return this._send(bytes(data, encoding), false, fn);
    }
    end(data, encoding, fn) {
      if (typeof data === 'function') { fn = data; data = undefined; }
      if (typeof encoding === 'function') { fn = encoding; encoding = undefined; }
      this._send(data == null ? Buffer.alloc(0) : bytes(data, encoding), true, fn);
      return this;
    }
    _failWrites(error) {
      // Set iteration preserves submission order. Ignore late socket receipts.
      this._writeError = error;
      const reject = ({callback}) => { if (callback) defer(() => callback(error)); };
      this._pending.forEach(reject);
      this._pending.clear();
      this._queue.forEach(reject);
      this._queue.length = 0;
      if (this.#finishRegistration && !this.writableFinished) {
        const entry = this.#finishRegistration;
        this.#finishRegistration = undefined;
        this.#rejectFinish(entry, error);
      }
    }
    #rejectFinish({callback, slot}, error) {
      if (slot?.settled) return;
      // A caller may have retained the once wrapper through rawListeners.
      // Claim failure before removeListener can reenter that wrapper.
      if (slot) slot.settled = true;
      try { removeOwned(this, 'finish', slot); }
      finally { defer(() => callback(error)); }
    }
    #retire() {
      this.#stopped = true;
      this.destroyed = true;
      this._reader = undefined;
      this._deadline = undefined;
      if (this._timer != null) clearTimer(this._timer);
      this.#unlisten?.();
      this.#unlisten = undefined;
    }
    #detach() {
      this.#untrack?.();
      this.#untrack = undefined;
      const handlers = this.#handlers;
      this.#handlers = undefined;
      if (handlers) detach(this.#socket, handlers);
    }
    #upgrade({message, head}) {
      const socket = this.#socket;
      this.res = message;
      this.#retire();
      try {
        this.#detach();
        if (!this.listenerCount('upgrade')) return socket.destroy();
        renewIdle.handoff(socket);
        socket.emit('agentRemove');
        if (!this.emit('upgrade', message, socket, head)) socket.destroy();
      } catch (error) {
        socket.destroy();
        throw error;
      } finally {
        this.closed = true;
        this.emit('close');
      }
    }
    #stop(success, error) {
      if (this.#stopped) return;
      this.#retire();
      try {
        if (!success || this._queue.length)
          this._failWrites(error ?? failure('Request closed', 'ERR_STREAM_DESTROYED'));
      } catch (err) {
        this.#socket?.destroy();
        throw err;
      }
      if (!success) return this.#socket?.destroy();
      if (this.#pool && this.writableFinished && !this._blocked &&
          !this._eof && !this.res.headers.upgrade &&
          !/(?:^|,)\s*close\s*(?:,|$)/i.test(this.res.headers.connection || '')) {
        // A failed pool admission must not swallow an already complete response.
        try {
          this.#detach();
          admit(this.#pool, this.#key, this.#socket);
        } catch { this.#socket.destroy(); }
      } else endSocket(this.#socket);
    }
    #complete() {
      if (this.#stopped) return;
      // A newListener hook can synchronously resume a paused response.
      // Finish admitting the terminal write before handing the socket back.
      const entry = this.#finishRegistration;
      if (entry && !entry.slot && this._queue.every(item => !item.chunk.length)) {
        entry.responseReady = true;
        return;
      }
      this._checkDeadline();
      this.#deliverResponse();
    }
    #deliverResponse() {
      this.res.complete = true;
      this.#stop(true);
      try { this.res.emit('end'); }
      finally {
        try { this.res.emit('close'); }
        finally { this.emit('close'); }
      }
    }
    _fail(e) {
      if (this.destroyed) return;
      try { this.#stop(false, e); }
      finally { this._closed(e); }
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
        try { this.#stop(false, error); }
        finally { defer(() => this._closed(error)); }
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
    function get(...args) {
      const req = request(...args);
      try { return req.end(); }
      catch (error) { req.destroy(); throw error; }
    }
    return {request, get, Agent, ClientRequest, IncomingMessage, maxHeaderSize: HEADER_LIMIT};
  }
  const http = client('http:'), https = client('https:');

  // Reflect only the request methods accepted by the local server parser.
  http.METHODS = serverMethods.slice();
  // Public reason phrases are lookup data. Never interpolate a mutable export on the wire.
  const reasons = {
    100:'Continue', 101:'Switching Protocols', 102:'Processing', 103:'Early Hints',
    200:'OK', 201:'Created', 202:'Accepted', 203:'Non-Authoritative Information',
    204:'No Content', 205:'Reset Content', 206:'Partial Content', 207:'Multi-Status',
    208:'Already Reported', 226:'IM Used',
    300:'Multiple Choices', 301:'Moved Permanently', 302:'Found', 303:'See Other',
    304:'Not Modified', 305:'Use Proxy', 307:'Temporary Redirect', 308:'Permanent Redirect',
    400:'Bad Request', 401:'Unauthorized', 402:'Payment Required', 403:'Forbidden',
    404:'Not Found', 405:'Method Not Allowed', 406:'Not Acceptable',
    407:'Proxy Authentication Required', 408:'Request Timeout', 409:'Conflict', 410:'Gone',
    411:'Length Required', 412:'Precondition Failed', 413:'Payload Too Large', 414:'URI Too Long',
    415:'Unsupported Media Type', 416:'Range Not Satisfiable', 417:'Expectation Failed',
    418:"I'm a Teapot", 421:'Misdirected Request', 422:'Unprocessable Entity', 423:'Locked',
    424:'Failed Dependency', 425:'Too Early', 426:'Upgrade Required', 428:'Precondition Required',
    429:'Too Many Requests', 431:'Request Header Fields Too Large', 451:'Unavailable For Legal Reasons',
    500:'Internal Server Error', 501:'Not Implemented', 502:'Bad Gateway', 503:'Service Unavailable',
    504:'Gateway Timeout', 505:'HTTP Version Not Supported', 506:'Variant Also Negotiates',
    507:'Insufficient Storage', 508:'Loop Detected', 509:'Bandwidth Limit Exceeded',
    510:'Not Extended', 511:'Network Authentication Required'
  };

  http.STATUS_CODES = {...reasons};

  function responseHeader(headers, name, value) {
    name = nameOf(name);
    check(!['connection','transfer-encoding','upgrade'].includes(name), 'Framing managed by server');
    headers.set(name, value);
  }

  // Local service subset. One in-flight request per socket, no pipelining.
  class ServerResponse extends EventEmitter {
    #headers = new Headers();
    #starting = false;
    #headersSent = false;
    #headFailed = false;
    #sent = 0;
    #length;
    #done;
    #empty;
    constructor(request, done) {
      super();
      this.socket = request.socket;
      this.#empty = request.method === 'HEAD';
      this.#done = done;
      this.statusCode = 200;
      this.writableEnded = false;
      this.close = /(?:^|,)\s*close\s*(?:,|$)/i.test(request.headers.connection || '');
    }
    get writable() { return !this.#headFailed && !this.closed && !this.writableEnded; }
    get headersSent() { return this.#headersSent; }
    #checkHeaders() {
      if (this.#starting || this.#headersSent) throw failure('Headers sent', 'ERR_HTTP_HEADERS_SENT');
    }
    getHeader(name) { return this.#headers.get(name) ?? undefined; }
    getHeaders() { return Object.assign(Object.create(null), Object.fromEntries(this.#headers)); }
    hasHeader(name) { return this.#headers.has(name); }
    removeHeader(name) {
      this.#checkHeaders();
      this.#headers.delete(name);
    }
    setHeader(name, value) {
      this.#checkHeaders();
      responseHeader(this.#headers, name, value);
      return this;
    }
    writeHead(code, message, fields) {
      this.#start(true, code, message, fields);
      return this;
    }
    #start(explicit = false, code, message, fields) {
      if (!explicit && this.#headersSent && !this.#starting) return;
      this.#checkHeaders();
      this.#starting = true;
      try {
        if (!explicit) code = this.statusCode;
        if (typeof message !== 'string') {
          fields = message;
          message = this.statusMessage;
        }
        // Stage the object form so rejected fields leave existing headers intact.
        let headers = this.#headers;
        if (fields !== undefined) {
          if (!fields || typeof fields !== 'object' || Array.isArray(fields))
            throw new TypeError('Expected response header object');
          headers = new Headers(headers);
          for (const key of Object.keys(fields)) responseHeader(headers, key, fields[key]);
        }
        this.#sendHead(code, message, headers);
      } finally { this.#starting = false; }
    }
    #sendHead(code, reason, headers) {
      if (!Number.isInteger(code) || code < 200 || code >= 600)
        throw Object.assign(new RangeError('Invalid status code'), {code:'ERR_HTTP_INVALID_STATUS_CODE'});
      reason ??= Object.hasOwn(reasons, code) ? reasons[code] : 'unknown';
      if (typeof reason !== 'string' || invalidValue.test(reason))
        throw Object.assign(new TypeError('Invalid status message'), {code:'ERR_INVALID_CHAR'});
      const empty = this.#empty || emptyStatus(code);
      const length = headers.get('content-length');
      let size;
      if (length !== null) {
        check(/^\d+$/.test(length) && code !== 204 && (code !== 205 || +length === 0));
        size = limit(+length, STREAM_LIMIT, 'response length');
      }
      let text = 'HTTP/1.1 ' + code + ' ' + reason + '\r\n';
      for (const [k,v] of headers) text += k + ': ' + v + '\r\n';
      if (!empty && size === undefined) text += 'Transfer-Encoding: chunked\r\n';
      else if (code === 205 && size === undefined) text += 'Content-Length: 0\r\n';
      text += 'Connection: ' + (this.close ? 'close' : 'keep-alive') + '\r\n\r\n';
      limit(text.length, HEADER_LIMIT, 'response header');
      // Public setters can throw or re-enter. Finish them before committing
      // framing or handing a single byte to the transport.
      const bytes = Buffer.from(text, 'latin1');
      // Node assigns the reason first. A rejected reason must not change
      // the code used by a subsequent implicit end().
      this.statusMessage = reason;
      this.statusCode = code;
      const socket = this.socket;
      this.#empty = empty;
      this.#length = size;
      this.#headers = headers;
      this.#headersSent = true;
      try { socket.write(bytes); }
      catch (error) {
        // A transport may have accepted part of the head before throwing.
        // Retire the connection rather than retry an ambiguous write.
        this.#headFailed = true;
        // Public accessors and cleanup hooks must not mask the write error
        // or reopen the response while the transport is being retired.
        try { socket.destroy(); } catch {}
        try { this.writableEnded = true; } catch {}
        throw error;
      }
    }
    write(data) {
      check(!this.#headFailed && !this.writableEnded, 'Response ended');
      const chunk = bytes(data);
      limit(chunk.length, 65536, 'server chunk');
      this.#start();
      if (this.#empty || !chunk.length) return true;
      if (this.#length !== undefined) {
        if (this.#sent + chunk.length > this.#length) this.#mismatch();
        this.#sent += chunk.length;
        return this.socket.write(chunk);
      }
      this.#sent = limit(this.#sent + chunk.length, STREAM_LIMIT, 'server response');
      return this.socket.write(Buffer.concat([
        Buffer.from(chunk.length.toString(16) + '\r\n'), chunk, Buffer.from('\r\n')
      ]));
    }
    #mismatch() {
      this.writableEnded = true;
      this.socket.destroy();
      throw failure('Response length mismatch', 'ERR_HTTP_CONTENT_LENGTH_MISMATCH');
    }
    end(data) {
      check(!this.#headFailed && !this.writableEnded, 'Response ended');
      if (data != null) this.write(data);
      this.#start();
      this.writableEnded = true;
      if (!this.#empty && this.#length !== undefined && this.#sent !== this.#length) this.#mismatch();
      this.socket.write(this.#empty || this.#length !== undefined ? '' : '0\r\n\r\n', err => {
        try {
          if (err == null) {
            this.writableFinished = true;
            this.#done();
            this.emit('finish');
          }
        } finally { this._close(); }
      });
      return this;
    }
    _close() {
      if (this.closed) return;
      this.closed = true;
      this.emit('close');
    }
  }

  function serve(server, socket, connections) {
    let current, idle = true, requests = 0;
    const retire = () => {
      if (idle) endSocket(socket);
      else if (current.response) current.response.close = true;
    };
    function reset() {
      const pair = current = {
        socket,
        destroyed:false,
        destroy(err) {
          if (this !== current || this.destroyed) return;
          this.destroyed = true;
          socket.destroy(err);
        },
        _fail(err) { this.destroy(err); },
        _checkDeadline() {},
        begin(msg) {
          this.message = msg;
          const res = this.response = new ServerResponse(msg, () => this.advance());
          if (++requests >= 100 || !server.listening) res.close = true;
          server.emit('request', msg, res);
        },
        _complete() {
          this.message.complete = true;
          this.message.emit('end');
          this.advance();
        },
        advance() {
          if (this !== current || this.destroyed || !this.message.complete || !this.response.writableFinished) return;
          this.destroyed = true;
          this.closed = true;
          try { this.message.emit('close'); }
          finally {
            if (this.response.close || !server.listening) endSocket(socket);
            else { idle = true; reset(); socket.resume(); }
          }
        }
      };
      pair._reader = parser(pair, HEADER_LIMIT, BODY_LIMIT, () => pair._complete(), server);
    }
    reset();
    function onData(chunk) {
      if (current.destroyed) return;
      idle = false;
      const pair = current;
      let upgrade;
      try { upgrade = pair._reader.push(chunk); }
      catch (err) { pair.destroy(err); return; }
      if (!upgrade) return;
      pair.destroyed = true;
      connections.delete(retire);
      untrack();
      try {
        detach(socket, handlers);
        renewIdle.handoff(socket);
        if (!server.emit('upgrade', upgrade.message, socket, upgrade.head)) socket.destroy();
      } catch (error) {
        socket.destroy();
        throw error;
      }
    }
    function onDrain() { current.response?.emit('drain'); }
    function onError(err) { server.emit('clientError', err, socket); }
    function onEnd() {
      if (!connections.has(retire)) return;
      if (idle || !current.message?.complete) return socket.destroy();
      if (current.destroyed) return;
      // FIN cannot distinguish cancellation from a reader waiting for a
      // delayed reply. HTTP defaults to closing, but let an accepted end
      // flush and let explicit half-open servers own their response lifetime.
      if (!server.httpAllowHalfOpen && !current.response.writableEnded) return endSocket(socket);
      current.response.close = true;
    }
    const handlers = [['data', onData], ['drain', onDrain], ['error', onError], ['end', onEnd]];
    const untrack = renewIdle.onRetire(socket, () => {
      connections.delete(retire);
      current.destroyed = true;
      const message = current.closed ? null : current.message;
      current.closed = true;
      try {
        try { current.response?._close(); }
        finally { detach(socket, handlers); }
      }
      finally {
        if (message) {
          try {
            if (!message.complete) {
              message.aborted = true;
              message.emit('aborted');
            }
          } finally { message.emit('close'); }
        }
      }
    });
    connections.add(retire);
    attach(socket, handlers, () => connections.has(retire));
  }
  http.ServerResponse = ServerResponse;
  http.createServer = listener => {
    const connections = new Set();
    const server = net.createServer({allowHalfOpen:true}, socket => serve(server, socket, connections));
    server.httpAllowHalfOpen = false;
    if (listener) server.on('request', listener);
    const close = server.close.bind(server);
    server.close = cb => {
      close(cb);
      for (const retire of connections) retire();
      return server;
    };
    return server;
  };

  // Hold at most one socket read beyond the high water mark. Codec output
  // from that read is additionally bounded by maxOutputBytes.
  const resolved = Promise.resolve.bind(Promise);
  const rejected = Promise.reject.bind(Promise);
  class BodyStream {
    #incoming;
    constructor(source) {
      this.#incoming = !!source;
      this.source = source;
      this.queue = [];
      this.pending = [];
      this.buffered = 0;
      this.locked = this.used = this.done = false;
    }
    snapshot() {
      if (this.#incoming || this.used || this.locked || !this.done || this.failed || this.queue.length > 1)
        throw new TypeError('Cannot clone consumed, locked or streaming body');
      return this.queue[0] ?? Buffer.alloc(0);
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
        if ((this.buffered >= 65536 || this.queue.length >= 4096) && !this.paused && this.source) {
          this.paused = true;
          this.source.pause();
        }
      }
    }
    finish(error) {
      if (this.done) return;
      this.done = true;
      if (this.failed) error = this.error;
      else {
        this.failed = arguments.length !== 0 || !!this.signal?.aborted;
        if (this.signal?.aborted) error = abortReason(this.signal);
        this.error = error;
      }
      if (this.failed) this.queue.length = this.buffered = 0;
      for (const {resolve, reject} of this.pending)
        if (this.failed) reject(error);
        else resolve({done: true, value: undefined});
      this.pending.length = 0;
      this.source = null;
    }
    _read() {
      this.used = true;
      if (this.failed) throw this.error;
      if (this.done && !this.queue.length) return {done: true, value: undefined};
      if (this.signal?.aborted) {
        this.queue.length = this.buffered = 0;
        this.failed = true;
        this.error = abortReason(this.signal);
        throw this.error;
      }
      if (this.queue.length) {
        const value = this.queue.shift();
        this.buffered -= value.length;
        if (this.paused && this.buffered < 32768 && this.queue.length < 2048 && this.source) {
          this.paused = false;
          this.source.resume();
        }
        return {done: false, value};
      }
      limit(this.pending.length + 1, 64, 'pending reads');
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
        // A pending read already has its own promise. Preserve rejection
        // semantics for synchronous validation and buffered reads.
        read: () => {
          try { active(); return resolved(this._read()); }
          catch (error) { return rejected(error); }
        },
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
      this.ca = snapshotCA(this.ca);
      if (init.rejectUnauthorized === false) throw new TypeError('TLS verification required');
    }
    clone() {
      // Request inputs currently materialize as a bounded single chunk.
      // Never share a mutable queue or tee a live response stream.
      const body = this.body;
      return new Request(this, body ? {body: body.snapshot()} : {});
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
    // A small compressed slice bounds synchronous expansion before pause takes effect.
    let compressed, offset;
    const body = noBody ? null : new BodyStream({
      pause: () => msg.pause(),
      destroy: () => msg.destroy(),
      resume() {
        try {
          pump();
          if (!body.paused) msg.resume();
        } catch (err) { msg.destroy(err); }
      }
    });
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
    function pump() {
      while (compressed && !body.paused) {
        const end = Math.min(offset + 256, compressed.length);
        codec.process(compressed.subarray(offset, end), emit);
        offset = end;
        if (offset === compressed.length) compressed = undefined;
      }
    }
    if (body) body.signal = request.signal;
    try {
      msg.on('data', chunk => {
        if (!codec) return emit(chunk);
        compressed = chunk;
        offset = 0;
        pump();
      });
      msg.on('end', () => {
        try { codec?.finish(emit); body?.finish(); }
        catch (error) { body?.finish(error); }
      });
      msg.on('error', error => body?.finish(error));
      msg.on('close', () => codec?.close());
    } catch (error) {
      codec?.close();
      throw error;
    }
    return new Response(body, {
      status, statusText: msg.statusMessage, headers: msg.headers, url: url.href, redirected
    });
  }

  async function requestBytes(request, deadline) {
    const {body, signal} = request;
    const reason = () => abortReason(signal);
    if (!body || body.locked || body.used) {
      if (signal?.aborted) throw reason();
      return body ? request._consume() : null;
    }
    let lease, unlisten;
    const stop = error => {
      const source = body.source;
      body.finish(error);
      source?.destroy();
    };
    const abort = () => stop(reason());
    try {
      if (signal?.aborted) throw reason();
      if (signal != null) unlisten = observeAbort(signal, abort);
      if (deadline !== undefined) {
        const remaining = Math.ceil(deadline - now());
        const expired = () => failure('Request body timeout', 'ETIMEDOUT');
        if (remaining <= 0) throw expired();
        lease = timer(() => stop(expired()), remaining);
      }
      return await request._consume();
    } catch (err) {
      stop(err);
      throw err;
    } finally {
      if (lease != null) clearTimer(lease);
      unlisten?.();
    }
  }

  async function fetch(input, init) {
    const request = new Request(input, init);
    const {headers, signal, timeout, maxBodySize, maxHeaderSize} = request;
    const ca = snapshotCA(request.ca, true);
    const deadline = timeout ? now() + limit(timeout, 2147483647, 'timeout') : undefined;
    const max = limit(request.maxRedirects ?? 20, 20, 'redirect limit');
    let url = endpoint(request.url), method = request.method;
    let data = await requestBytes(request, deadline);
    for (const key of ['host', 'connection', 'transfer-encoding', 'content-length', 'upgrade'])
      headers.delete(key);
    if (!headers.has('accept-encoding'))
      headers.set('accept-encoding', compression?.createCodec ? 'gzip' : 'identity');

    for (let count = 0; ; count++) {
      if (signal?.aborted) throw abortReason(signal);
      const response = await new Promise((resolve, reject) => {
        const transport = url.protocol === 'https:' ? https : http;
        const req = transport.request(url, {method, headers, signal, timeout, ca, maxBodySize, maxHeaderSize});
        const onResponse = msg => {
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
        };
        try {
          req._deadline = deadline;
          req.on('error', error => {
            if (signal?.aborted) { reject(abortReason(signal)); return; }
            // Preserve transport diagnostics and the original cause on Fetch failures.
            reject(Object.assign(new TypeError('fetch failed: ' + error.message),
                                 {code:error.code, cause:error}));
          });
          req.once('response', onResponse);
          req.end(data);
        } catch (error) { req.destroy(); reject(error); }
      });
      if (response) return response;
    }
  }

  // Data-only events for EventTarget consumers. No transferable ports.
  class MessageEvent extends Event {
    #data;
    #origin;
    #lastEventId;
    constructor(type, init = {}) {
      if (!arguments.length) throw new TypeError('Event type required');
      super(type, init);
      if (init?.source != null) throw new TypeError('Message sources unsupported');
      const ports = init?.ports;
      if (ports !== undefined && (!Array.isArray(ports) || ports.length))
        throw new TypeError('Message ports unsupported');
      this.#data = init?.data ?? null;
      const origin = init?.origin;
      this.#origin = origin === undefined ? '' : String(origin);
      const lastEventId = init?.lastEventId;
      this.#lastEventId = lastEventId === undefined ? '' : String(lastEventId);
    }
    get data() { return this.#data; }
    get origin() { return this.#origin; }
    get lastEventId() { return this.#lastEventId; }
    get source() { return null; }
    get ports() { return emptyPorts; }
    get [Symbol.toStringTag]() { return 'MessageEvent'; }
  }
  const emptyPorts = Object.freeze([]);

  // Single-session SSE. Keep partial UTF-8 as bytes until the line boundary.
  // The caller owns reconnection policy, including any Last-Event-ID.
  class EventSource extends EventEmitter {
    static CONNECTING = 0;
    static OPEN = 1;
    static CLOSED = 2;
    #controller = new AbortController();
    #state = 0;
    get readyState() { return this.#state; }
    constructor(input, options = {}) {
      super();
      if (options.withCredentials) throw new TypeError('Credentials unsupported');
      this.url = endpoint(input).href;
      this.withCredentials = false;
      const ca = snapshotCA(options.ca, true), timeout = options.timeout;
      defer(() => this.#consume(ca, timeout)).catch(error => {
        if (this.#state === 2) return;
        this.close();
        this.#dispatch('error', {error});
      });
    }
    addEventListener(type, fn) { this.on(type, fn); }
    removeEventListener(type, fn) { this.off(type, fn); }
    close() {
      if (this.#state === 2) return;
      this.#state = 2;
      this.#controller.abort();
    }
    #dispatch(type, fields = {}) {
      const ev = {type, target:this, ...fields};
      if (['open','message','error'].includes(type)) this['on'+type]?.(ev);
      if (type !== 'error' || this.listenerCount(type)) this.emit(type, ev);
    }
    async #consume(ca, timeout) {
      if (this.#state === 2) return;
      const response = await fetch(this.url, {
        signal:this.#controller.signal, ca, timeout, redirect:'error',
        headers:{accept:'text/event-stream'}, maxBodySize:STREAM_LIMIT
      });
      if (this.#state === 2) return;
      if (response.status !== 200 || !/^text\/event-stream(?:\s*;|$)/i.test(response.headers.get('content-type') || ''))
        throw new TypeError('Expected an SSE response');
      this.#state = 1;
      this.#dispatch('open');
      const lineLimit = 16384;
      let line;
      let used = 0, first = true, cr = false, id = '', kind = '', data = '';
      const origin = new URL(response.url).origin;
      const accept = value => {
        if (first) value = value.replace(/^\ufeff/, '');
        first = false;
        if (!value) {
          if (data.length)
            this.#dispatch(kind || 'message', {origin, lastEventId:id, data:data.slice(0,-1)});
          data = kind = '';
          return;
        }
        const split = value.indexOf(':');
        const key = split === -1 ? value : value.slice(0,split);
        value = split === -1 ? '' : value.slice(split+1).replace(/^ /,'');
        if (key === 'data') {
          limit(data.length + value.length + 1, 65536, 'event size');
          data += value + '\n';
        } else if (key === 'id' && !value.includes('\0')) id = value;
        else if (key === 'event') kind = value;
      };
      for await (const chunk of response.body) {
        // Track both delimiters so LF-only and CR-only streams stay linear.
        let nextCR = chunk.indexOf(13), nextLF = chunk.indexOf(10);
        let start = cr && chunk[0] === 10 ? 1 : 0;
        cr = false;
        while (start < chunk.length) {
          if (this.#state === 2) return;
          if (nextCR >= 0 && nextCR < start) nextCR = chunk.indexOf(13, start);
          if (nextLF >= 0 && nextLF < start) nextLF = chunk.indexOf(10, start);
          const end = Math.min(nextCR < 0 ? chunk.length : nextCR, nextLF < 0 ? chunk.length : nextLF);
          const size = limit(used + end - start, lineLimit, 'event line');
          // Only split lines need private bytes across reads, including any
          // incomplete UTF-8 sequence. Decode complete lines in place.
          if (used || end === chunk.length) {
            line ??= Buffer.alloc(lineLimit);
            if (end > start) line.set(chunk.subarray(start, end), used);
            used = size;
            if (end === chunk.length) break;
            accept(line.toString('utf8', 0, used));
            used = 0;
          } else accept(chunk.toString('utf8', start, end));
          start = end + 1;
          if (end === nextCR) {
            if (start === chunk.length) cr = true;
            else if (chunk[start] === 10) ++start;
          }
        }
      }
      if (this.#state !== 2) {
        this.close();
        this.#dispatch('error', {error:failure('Event stream ended', 'EOF')});
      }
    }
  }

  return {http, https, fetch, Headers, Request, Response, EventSource, MessageEvent};
})
