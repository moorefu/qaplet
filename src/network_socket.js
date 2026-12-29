// SPDX-License-Identifier: MIT
(function(bindings, dns, Buffer, EventEmitter) {
  'use strict';
  const delay = globalThis.setTimeout;
  const defer = fn => Promise.resolve().then(fn);
  const lookup = dns.lookup;
  const now = performance.now.bind(performance);
  const from = Buffer.from.bind(Buffer);
  const apply = Reflect.apply;
  const typed = Object.getPrototypeOf(Uint8Array.prototype);
  const getter = key => Object.getOwnPropertyDescriptor(typed, key).get;
  const tag = getter(Symbol.toStringTag), lengthOf = getter('length');
  const storage = getter('buffer'), offsetOf = getter('byteOffset');
  const limit = 65536;
  const receiptWater = 2048, receiptLimit = 4096;

  function failure(code, reason) {
    return Object.assign(new Error(String(reason)), {code});
  }

  // The public registration hooks can abort, throw after attaching, or ignore
  // removal. Keep the original pair private and retire native records as well.
  function observeAbort(signal, cancel) {
    const {abort} = bindings;
    if (signal.aborted) { defer(cancel); return; }
    let registering = true, pending = false;
    const listener = () => {
      if (registering) pending = true;
      else cancel();
    };
    const release = () => {
      try { abort.remove(signal, listener); } catch { /* Roll back below. */ }
      abort.rollback(signal, listener);
    };
    try {
      abort.listen(signal, listener, true);
      if (signal.aborted || pending) {
        release();
        defer(cancel);
        return;
      }
      registering = false;
      return release;
    } catch (error) {
      release();
      throw error;
    }
  }

  const U8 = Uint8Array, AB = ArrayBuffer, decode = Buffer.prototype.toString;
  // Read the intrinsic visible range, including for Buffer subclasses. Keep
  // Request.ca as bytes, but use immutable PEM for transport and redirects.
  function snapshotCA(ca, asText = false) {
    if (ca == null || typeof ca === 'string') return ca;
    if (ca instanceof AB) ca = new U8(ca);
    if (apply(tag, ca, []) !== 'Uint8Array') throw new TypeError('Expected PEM string or bytes');
    const size = apply(lengthOf, ca, []);
    if (size >= 1048576) throw new RangeError('CA bundle too large');
    if (asText) return apply(decode, ca, []);
    return from(new U8(apply(storage, ca, []), apply(offsetOf, ca, []), size));
  }

  function parse(args) {
    const cb = typeof args[args.length - 1] === 'function' ? args.pop() : undefined;
    const [arg, host] = args;
    const o = typeof arg === 'object' ? {...arg} : {port:arg, host};
    o.host = o.host ?? 'localhost';
    o.port = Number(o.port);
    if (!Number.isInteger(o.port) || o.port < 1 || o.port > 65535)
      throw new RangeError('TCP port must be in 1..65535');
    if (typeof o.host !== 'string' || !o.host || o.host.includes('\0'))
      throw new TypeError('Invalid TCP host');
    return [o, cb];
  }

  // One complete PEM per entry. Leave X.509 parsing to the TLS provider.
  // Return a string so all clients (including the Agent pool key) use the same snapshot.
  function createCABundle(certificates) {
    const count = Array.isArray(certificates) ? certificates.length : 0;
    if (!Number.isSafeInteger(count) || count < 1)
      throw new TypeError('Expected a nonempty array of PEM certificates');
    const parts = [];
    let size = 0;
    for (let i = 0; i < count; i++) {
      const pem = Object.hasOwn(certificates, i) ? certificates[i] : undefined;
      if (typeof pem !== 'string') throw new TypeError('Expected PEM certificate text');
      const newline = pem.endsWith('\n') ? '' : '\n';
      size += pem.length + newline.length;
      // Accepted input is ASCII. Reserve the final NUL within socket_open's limit.
      if (size >= 1048576) throw new RangeError('CA bundle too large');
      if (!/^-----BEGIN CERTIFICATE-----\r?\n[A-Za-z0-9+/][A-Za-z0-9+/\r\n]*={0,2}\r?\n-----END CERTIFICATE-----(?:\r?\n)?$/.test(pem))
        throw new TypeError('Expected one PEM certificate per entry');
      parts.push(pem + newline);
    }
    return parts.join('');
  }

  let renewIdle, acceptPeer;
  class Socket extends EventEmitter {
    #id;
    #retire;
    #closed = false;
    #unread = null;
    #awaitingData = false;
    #headScheduled = false;
    #explicitFlow = false;
    #readEnd = false;
    #corks = 0;
    #retryFlush = false;
    #queued = 0;
    get readable() { return !this.#closed && !this.#readEnd; }
    get writable() { return this.#started && !this.#closed && !this.#ended; }
    get writableLength() { return this.#bytes + this.#queued; }
    get _writableState() { return {length:this.writableLength, needDrain:this.#blocked}; }
    get _readableState() { return {endEmitted:this.#readEnd}; }
    isPaused() { return this.#paused; }
    read() {
      const data = this.#unread;
      this.#unread = null;
      if (data && !this.#paused) this.#flow(false);
      return data;
    }
    unshift(data) {
      if (!this.readable) throw new Error('Socket not readable');
      const part = from(data);
      if (!part.length) return;
      if (part.length + (this.#unread?.length ?? 0) > limit) throw new RangeError('Read queue limit');
      // Hold native reads (including EOF) behind the head until it is consumed.
      const previous = this.#unread;
      this.#unread = previous ? Buffer.concat([part, previous]) : from(part);
      if (!previous) {
        this.#flow(this.#paused);
        this.#scheduleHead();
      }
    }
    #attached(event) {
      if (event === 'data') {
        if (this.#awaitingData) {
          this.#awaitingData = false;
          if (!this.#paused && !this.#unread) this.#flow(false);
        }
        if (this.#unread) this.#scheduleHead();
      }
      return this;
    }
    on(event, fn) { super.on(event, fn); return this.#attached(event); }
    addListener(event, fn) { return this.on(event, fn); }
    once(event, fn) { super.once(event, fn); return this.#attached(event); }
    prependListener(event, fn) { super.prependListener(event, fn); return this.#attached(event); }
    prependOnceListener(event, fn) { super.prependOnceListener(event, fn); return this.#attached(event); }
    #scheduleHead() {
      if (this.#headScheduled || this.#paused || !(this.#explicitFlow || this.listenerCount('data'))) return;
      this.#headScheduled = true;
      defer(() => {
        this.#headScheduled = false;
        if (!this.#paused && this.readable && this.#unread && (this.#explicitFlow || this.listenerCount('data')))
          this.emit('data', this.read());
      });
    }
    cork() { this.#corks++; }
    uncork() {
      if (!this.#corks) return;
      // Keep the final cork on admission failure so later writes cannot pass it.
      if (this.#corks === 1 && !this.connecting && !this.#closed) this.#flush();
      this.#corks--;
    }
    #flush() {
      if (this.#bytes) {
        let ok;
        try { ok = bindings.write(this.#id, Buffer.concat(this.#pending).buffer, true); }
        catch (err) {
          // A native drain must wake the writer even while this batch is retained.
          this.#retryFlush = this.#blocked && this.#queued > 0;
          throw err;
        }
        this.#retryFlush = false;
        this.#blocked ||= !ok;
        this.#queued += this.#bytes;
      } else if (this.#callbacks.length > this.#submitted) bindings.write(this.#id, null, true);
      this.#submitted = this.#callbacks.length;
      this.#pending = [];
      this.#bytes = 0;
    }
    get destroyed() { return this.#closed; }
    #unlisten;
    #cancel;
    #paused = false;
    #ended = false;
    #pending = [];
    #callbacks = [];
    // Only this prefix is covered by the next native flush receipt.
    #submitted = 0;
    #bytes = 0;
    #blocked = false;
    #started = false;
    constructor() {
      super();
      this.connecting = false;
    }
    connect(...args) { return this.start(false, ...args); }
    start(secure, ...args) {
      const [o, cb] = parse(args);
      if (this.#started || this.#closed) throw new Error('Socket already used');
      const {host, port, signal} = o;
      const timeout = o.timeout || 30000;
      if (!Number.isInteger(timeout) || timeout < 1 || timeout > 2147483647)
        throw new RangeError('Invalid deadline');
      const name = secure ? o.servername ?? host : null;
      let pem = null;
      if (secure) {
        if (o.rejectUnauthorized === false || typeof name !== 'string' ||
            !name || name.includes('\0') || !o.ca)
          throw new TypeError('TLS requires a hostname and trusted CA');
        pem = snapshotCA(o.ca, true);
        if (!pem || pem.includes('\0')) throw new TypeError('Invalid PEM');
      }
      const type = secure ? 'secureConnect' : 'connect';
      if (cb) this.once(type, cb);
      this.#started = this.connecting = true;
      this.#cancel = new AbortController();
      if (signal) {
        try {
          const release = observeAbort(signal, () => this.destroy(failure('ABORT_ERR', 'Connection aborted')));
          if (this.#closed) release?.();
          else this.#unlisten = release;
          if (!release || this.#closed) return this;
        } catch (error) {
          if (cb) this.off(type, cb);
          this.destroy();
          throw error;
        }
      }
      const deadline = now() + timeout;
      const done = (event, data) => this.#event(event, data, type, o.allowHalfOpen);
      defer(() => {
        if (this.#closed) return;
        const opts = {family:o.family ?? 0, all:true, timeout, signal:this.#cancel.signal};
        lookup(host, opts, (err, rows) => {
          if (this.#closed) return;
          if (err) { this.destroy(err); return; }
          try {
            const addr = rows.find(row => row.family === 4) ?? rows[0];
            this.remoteAddress = addr.address;
            this.remotePort = port;
            const remaining = Math.ceil(deadline - now());
            if (remaining <= 0) throw failure('ETIMEDOUT', 'Connection deadline');
            const address = addr.address;
            if (this.#closed) return;
            this.#id = bindings.open(address, port, name, pem, remaining, done, timeout);
          } catch (e) { this.destroy(e); }
        });
      }).catch(err => this.destroy(err));
      return this;
    }
    #event(event, data, type, allowHalfOpen) {
      if (this.#closed) return;
      if (event === 'error') {
        const code = /timeout|deadline|ETIMEDOUT/i.test(data) ? 'ETIMEDOUT' : 'ERR_SOCKET';
        this.destroy(failure(code, data));
      } else if (event === 'connect') {
        this.connecting = false;
        try {
          if (!this.#corks) this.#flush();
          if (this.#ended) bindings.end(this.#id);
          if (this.#paused || this.#unread) bindings.pause(this.#id, true);
        } catch (err) { this.destroy(err); return; }
        this.emit(type);
      } else if (event === 'data') {
        if (this.#awaitingData) {
          // After local FIN, a peer may send either EOF or a final payload.
          // Preserve one native block and pause before the next read or EOF.
          this.#unread = from(data);
          this.#flow(this.#paused);
        } else this.emit('data', from(data));
      } else if (event === 'close') {
        this.#id = undefined;
        this.destroy();
      } else if (event === 'end') {
        this.#readEnd = true;
        this.emit('end');
        if (!this.#closed && !this.#ended && !allowHalfOpen) this.end();
      } else if (event === 'drain' || event === 'flushed') {
        this.#queued = 0;
        const pending = this.#callbacks.splice(0, this.#submitted);
        this.#submitted = 0;
        const drain = this.#blocked && (this.#retryFlush || (!this.#bytes && !this.#callbacks.length));
        if (drain) this.#blocked = false;
        for (const cb of pending) cb();
        if (drain && !this.#blocked && !this.#closed) this.emit('drain');
      }
    }
    static {
      acceptPeer = (id, allowHalfOpen, retire) => {
        const peer = new Socket();
        const result = bindings.server(id, (ev, data) => peer.#event(ev, data, null, allowHalfOpen));
        if (!result) return result;
        peer.#retire = retire;
        peer.#id = result.id;
        peer.#started = true;
        return peer;
      };
    }
    write(data, callback) {
      if (callback !== undefined && typeof callback !== 'function') throw new TypeError('Invalid callback');
      if (callback && this.#callbacks.length >= receiptLimit) throw new RangeError('TCP callback queue full');
      if (this.#closed || this.#ended || !this.#started) throw new Error('Socket not writable');
      const bytes = apply(tag, data, []) === 'Uint8Array' ? data : from(data);
      const size = apply(lengthOf, bytes, []);
      if (!size && !callback) return !this.#blocked;
      if (this.connecting || this.#corks) {
        // A connected cork can spill in order. Large writes go straight to
        // native admission without expanding the bounded staging buffer.
        if (size + this.#bytes > limit) {
          if (this.connecting) throw new RangeError('TCP preconnect queue full');
          this.#flush();
        }
        if (size <= limit) {
          // Snapshot the intrinsic range, including ArrayBuffer-backed views.
          if (size) this.#pending.push(from(new U8(apply(storage, bytes, []), apply(offsetOf, bytes, []), size)));
          if (callback) this.#callbacks.push(callback);
          this.#bytes += size;
          this.#blocked ||= this.#bytes + this.#queued >= limit || this.#callbacks.length >= receiptWater;
          return !this.#blocked;
        }
      }
      // The binding synchronously copies exactly the visible range before returning.
      const ok = bindings.write(this.#id, size ? apply(storage, bytes, []) : null,
                                true, apply(offsetOf, bytes, []), size);
      this.#queued += size;
      if (callback) {
        this.#callbacks.push(callback);
        this.#submitted++;
      }
      this.#blocked ||= !ok || this.#callbacks.length >= receiptWater;
      return !this.#blocked;
    }
    end(data) {
      if (data !== undefined) this.write(data);
      if (this.#corks) { this.#corks = 1; this.uncork(); }
      if (!this.#closed && !this.#ended && !this.connecting) bindings.end(this.#id);
      this.#ended = true;
      // A rejected handshake can finish on EOF with no data listener.
      if (this.#awaitingData) this.#flow(this.#paused);
      return this;
    }
    static {
      renewIdle = socket => !socket.#closed && bindings.renew(socket.#id);
      // Pause native reads, including EOF, while Upgrade has no raw consumer.
      renewIdle.handoff = socket => {
        if (!socket.listenerCount('data') && !socket.#closed) {
          socket.#explicitFlow = false;
          socket.#awaitingData = true;
          socket.#flow(socket.#paused);
        }
      };
      renewIdle.attached = (socket, event) => socket.#attached(event);
      renewIdle.observeAbort = observeAbort;
      renewIdle.snapshotCA = snapshotCA;
      renewIdle.onRetire = (socket, fn) => {
        const release = socket.#retire;
        // Run after the public close event, even if a listener throws.
        // Unlink at handoff so a reused connection cannot accumulate hooks.
        const retire = () => { try { fn?.(); } finally { release?.(); } };
        socket.#retire = retire;
        return () => {
          fn = undefined;
          if (socket.#retire === retire) socket.#retire = release;
        };
      };
    }
    pause() {
      this.#explicitFlow = false;
      return this.#flow(true);
    }
    resume() {
      // Resuming without a listener intentionally drains buffered input.
      // Defer once so a reader attached in this same turn still sees it.
      this.#explicitFlow = true;
      this.#awaitingData = false;
      this.#flow(false);
      if (this.#unread) this.#scheduleHead();
      return this;
    }
    #flow(paused) {
      this.#paused = paused;
      if (this.#id !== undefined && !this.connecting)
        bindings.pause(this.#id, paused || (this.#awaitingData && !this.#ended) || !!this.#unread);
      return this;
    }
    destroy(err) {
      if (this.#closed) return this;
      this.#closed = true;
      this.#bytes = this.#queued = this.#corks = this.#submitted = 0;
      this.#unread = null;
      this.connecting = false;
      this.#pending = [];
      const pending = this.#callbacks;
      this.#callbacks = [];
      this.#unlisten?.();
      this.#unlisten = undefined;
      try { this.#cancel?.abort(); }
      finally {
        if (this.#id !== undefined) bindings.close(this.#id);
        this.#id = undefined;
      }
      for (const cb of pending) defer(() => cb(err || failure('ERR_SOCKET_CLOSED', 'Socket closed')));
      defer(() => {
        try {
          try {
            if (err?.code === 'ETIMEDOUT') this.emit('timeout');
            if (err) this.emit('error', err);
          } finally { this.emit('close', !!err); }
        } finally {
          const retire = this.#retire;
          this.#retire = undefined;
          retire?.();
        }
      });
      return this;
    }
  }
  const connect = (...args) => new Socket().connect(...args);
  class Server extends EventEmitter {
    #listener;
    #peers = new Set();
    #draining = false;
    #half;
    constructor(options = {}, onConnection) {
      super();
      if (typeof options === 'function') onConnection = options;
      this.#half = !!options.allowHalfOpen;
      if (onConnection) this.on('connection', onConnection);
    }
    get listening() { return !!this.#listener && !this.#draining; }
    address() {
      return this.listening ? {address:'127.0.0.1', family:'IPv4', port:this.#listener.port} : null;
    }
    listen(port, host, cb) {
      if (typeof host === 'function') { cb = host; host = undefined; }
      if (port !== 0 || (host !== undefined && host !== '127.0.0.1'))
        throw new RangeError('Only 127.0.0.1 port 0 supported');
      if (this.#listener || this.#draining) throw new Error('Server already used');
      if (cb) this.once('listening', cb);
      this.#listener = bindings.server(null, (event, data) => {
        if (event === 'close') {
          this.#listener = undefined;
          this.#finish();
        } else if (event === 'error') {
          this.#draining = true;
          this.emit('error', failure('ERR_SOCKET', data));
        } else if (!this.#draining) {
          let peer;
          const listener = this.#listener;
          try {
            peer = acceptPeer(listener.id, this.#half, () => {
              this.#peers.delete(peer);
              this.#finish();
            });
            if (peer === false) {
              bindings.pause(listener.id, true);
              delay(() => {
                if (this.listening && this.#listener === listener) bindings.pause(listener.id, false);
              }, 50);
              return;
            }
            if (!peer) return;
            this.#peers.add(peer);
          } catch (e) {
            if (peer) peer.destroy();
            this.close();
            this.emit('error', e);
            return;
          }
          try { this.emit('connection', peer); }
          catch (err) { peer.destroy(); throw err; }
        }
      });
      defer(() => { if (this.listening) this.emit('listening'); });
      return this;
    }
    #finish() {
      if (this.#draining && !this.#listener && !this.#peers.size) {
        this.#draining = false;
        this.emit('close');
      }
    }
    close(cb) {
      if (!this.#listener && !this.#draining) throw new Error('Server not running');
      if (cb) this.once('close', cb);
      this.#draining = true;
      if (this.#listener) bindings.close(this.#listener.id);
      return this;
    }
  }
  const net = {Socket, connect, createConnection:connect, Server, createServer:(...args) => new Server(...args)};
  const tls = {createCABundle, connect:(...args) => new Socket().start(true, ...args)};
  return {net, tls, renewIdle};
})
