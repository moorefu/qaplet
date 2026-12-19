// SPDX-License-Identifier: MIT
(function(wsPrimitive, net, tls, Buffer, URL, EventEmitter) {
  'use strict';
  const timeout = globalThis.setTimeout, cancel = globalThis.clearTimeout;
  const session = Symbol();
  const maxFrame = 65535, maxMessage = 262144;
  // Private primitive: true requests a nonce, false a mask, a key its proof.
  const maskingKey = () => Buffer.from(wsPrimitive(false));
  const accept = key => Buffer.from(wsPrimitive(key)).toString('base64');
  const nonce = () => Buffer.from(wsPrimitive(true)).toString('base64');
  function check(ok) {
    if (!ok) throw new Error('Invalid or unsupported WebSocket message');
  }
  function decode(bytes) {
    const text = bytes.toString('utf8');
    const valid = Buffer.from(text);
    check(valid.length === bytes.length && valid.every((v,i) => v === bytes[i]));
    return text;
  }
  function codeOK(code) {
    return Number.isInteger(code) &&
      ((code >= 1000 && code <= 1014 && ![1004,1005,1006].includes(code)) ||
        (code >= 3000 && code <= 4999));
  }
  function headers(text, server, key) {
    const [line, ...lines] = text.split('\r\n');
    const fields = Object.create(null);
    for (const item of lines) {
      const match = /^([A-Za-z0-9-]+):[ \t]*([\x20-\x7e]*)$/.exec(item);
      check(match);
      const name = match[1].toLowerCase();
      check(!(name in fields));
      fields[name] = match[2].trim();
    }
    check(/^websocket$/i.test(fields.upgrade) && /(^|,)\s*upgrade\s*(,|$)/i.test(fields.connection));
    for (const field of ['content-length','transfer-encoding','sec-websocket-protocol','sec-websocket-extensions'])
      check(!(field in fields));
    if (server) {
      // A local test endpoint. Do not accept browser-originated requests.
      check(line === 'GET / HTTP/1.1' && fields.host && !('origin' in fields));
      const incoming = fields['sec-websocket-key'];
      check(fields['sec-websocket-version'] === '13' &&
        /^[A-Za-z0-9+/]{22}==$/.test(incoming) && Buffer.from(incoming,'base64').toString('base64') === incoming);
      return accept(incoming);
    }
    check(/^HTTP\/1\.1 101 [\x20-\x7e]*$/.test(line) && fields['sec-websocket-accept'] === accept(key));
  }

  class WebSocket extends EventEmitter {
    static CONNECTING = 0;
    static OPEN = 1;
    static CLOSING = 2;
    static CLOSED = 3;
    #state = 0;
    #socket;
    #server;
    #timer;
    #pending;
    #used = 0;
    #key;
    #parts = [];
    #size = 0;
    #opcode;
    #peerClose;
    #queued = 0;
    #writes = 0;
    #pongs = 0;
    #throttled = false;
    #failed = false;
    #closeFlushed = false;
    #ended = false;
    get readyState() { return this.#state; }
    get bufferedAmount() { return this.#queued; }
    #accepted;
    constructor(input, options = {}, accepted) {
      super();
      this.#server = input === session;
      let event, request;
      if (this.#server) {
        this.#socket = options;
        this.#accepted = accepted;
      } else {
        const raw = String(input);
        if (!/^wss?:\/\//i.test(raw) || raw.includes('#') || !options ||
            typeof options !== 'object' || Array.isArray(options))
          throw new TypeError('Expected a WebSocket URL without subprotocols');
        const url = new URL(raw.replace(/^ws/i,'http'));
        if (url.username || url.password) throw new TypeError('Credentials unsupported');
        const secure = url.protocol === 'https:';
        const host = url.hostname.replace(/^\[|\]$/g,'');
        const port = Number(url.port || (secure ? 443 : 80));
        const path = url.pathname + url.search;
        check(/^\/[\x21-\x7e]*$/.test(path) && /^[\x21-\x7e]+$/.test(url.host));
        this.url = raw;
        this.#key = nonce();
        request = 'GET ' + path + ' HTTP/1.1\r\nHost: ' + url.host +
          '\r\nConnection: Upgrade\r\nUpgrade: websocket\r\nSec-WebSocket-Version: 13\r\nSec-WebSocket-Key: ' +
          this.#key + '\r\n\r\n';
        check(request.length <= 16384);
        event = secure ? 'secureConnect' : 'connect';
        this.#socket = (secure ? tls : net).connect({host, port, ca:options.ca, signal:options.signal});
      }
      const s = this.#socket;
      const listeners = [];
      const on = (event, fn) => { listeners.push([event, fn]); s.on(event, fn); };
      const detach = () => {
        for (const [event, fn] of listeners) s.off(event, fn);
        listeners.length = 0;
        this.#accepted = undefined;
        this.#pending = this.#parts = this.#socket = undefined;
      };
      try {
        if (event) {
          const sendUpgrade = () => {
            s.off(event, sendUpgrade);
            if (this.#state === 0) {
              try { s.write(request); } catch (err) { this.#fail(err); }
            }
            request = undefined;
          };
          on(event, sendUpgrade);
        }
        on('error', err => this.#fail(err));
        on('end', () => {
          this.#ended = true;
          if (!this.#peerClose) s.destroy();
        });
        on('close', hadError => {
          this.#state = 3;
          cancel(this.#timer);
          detach();
          const wasClean = !hadError && !this.#failed && this.#ended && this.#closeFlushed && !!this.#peerClose;
          this.#emit('close', {...(this.#peerClose ?? {code:1006,reason:''}),wasClean});
        });
        on('data', chunk => {
          try { this.#read(chunk); } catch (err) { this.#fail(err); }
        });
        this.#timer = timeout(() => this.#fail(new Error('Upgrade timeout')), 5000);
      } catch (err) { detach(); s.destroy(); throw err; }
    }
    static createServer(listener) {
      if (typeof listener !== 'function') throw new TypeError('Expected listener');
      return net.createServer(socket => {
        new WebSocket(session, socket, listener);
      });
    }
    addEventListener(name, fn) { this.on(name, fn); }
    removeEventListener(name, fn) { this.off(name, fn); }
    #emit(type, fields) {
      const event = {type, target:this, ...fields};
      this['on'+type]?.(event);
      if (type !== 'error' || this.listenerCount(type)) this.emit(type, event);
    }
    #fail(error) {
      if (this.#state === 3 || this.#failed) return;
      this.#failed = true;
      cancel(this.#timer);
      this.#state = 2;
      this.#socket.destroy();
      this.#emit('error', {error});
    }
    #frame(opcode, payload) {
      const n = payload.length;
      check(n <= maxFrame);
      // Leave space for pong and close, independently of queued application writes.
      if (opcode < 8) check(this.#queued + n <= maxMessage && this.#writes < 1024);
      if (opcode === 10) check(this.#pongs < 64);
      const mask = this.#server ? null : maskingKey();
      const out = Buffer.alloc((n < 126 ? 2 : 4) + (mask ? 4 : 0) + n);
      out[0] = 128 | opcode;
      out[1] = (mask ? 128 : 0) | (n < 126 ? n : 126);
      let pos = 2;
      if (n >= 126) { out[pos++] = n >> 8; out[pos++] = n & 255; }
      if (mask) { out.set(mask,pos); pos += 4; }
      for (let i=0; i<n; ++i) out[pos+i] = mask ? payload[i]^mask[i%4] : payload[i];
      this.#socket.write(out, err => {
        if (opcode < 8) {
          this.#queued -= n;
          if (!--this.#writes && this.#throttled && !err) {
            this.#throttled = false;
            // Pausing transport cannot stop frames already in this read.
            // Retire them first, in order, observing the same watermarks.
            try {
              if (this.#used && !this.#failed) this.#read(Buffer.alloc(0));
              // A replayed Close still needs transport EOF for wasClean.
              // #read ignores all further frames after the peer Close.
              if (!this.#throttled) this.#socket?.resume();
            } catch (error) { this.#fail(error); }
          }
        }
        if (opcode === 10) --this.#pongs;
        if (opcode === 8 && !err) this.#closeFlushed = true;
      });
      if (opcode < 8) {
        this.#queued += n;
        ++this.#writes;
        // One receive can complete a partial frame and deliver another.
        // Stop accepting server input well before the hard message cap.
        // Resume at the actual receipt barrier, not on write submission.
        if (this.#server && !this.#throttled && (this.#queued >= 65536 || this.#writes >= 512)) {
          this.#throttled = true;
          this.#socket.pause();
        }
      }
      if (opcode === 10) ++this.#pongs;
    }
    send(data) {
      check(this.#state === 1);
      const text = typeof data === 'string';
      check(text || data instanceof ArrayBuffer || ArrayBuffer.isView(data));
      const payload = ArrayBuffer.isView(data) ? new Uint8Array(data.buffer,data.byteOffset,data.byteLength)
        : Buffer.from(data);
      this.#frame(text ? 1 : 2, payload);
    }
    #armClose() {
      cancel(this.#timer);
      const expire = () => {
        this.#failed = true;
        this.#socket?.destroy();
      };
      try { this.#timer = timeout(expire, 2000); }
      catch (err) {
        // Peer close runs in the data handler. Let its catch deliver the
        // failure once. A local close has only the synchronous caller.
        if (!this.#peerClose) expire();
        throw err;
      }
    }
    close(code = 1000, reason = '') {
      if (this.#state >= 2) return;
      if (!this.#state) {
        this.#state = 2;
        this.#socket.destroy();
        return;
      }
      const text = Buffer.from(String(reason));
      check(text.length <= 123 && (code === 1000 || (code >= 3000 && codeOK(code))));
      this.#frame(8, Buffer.concat([Buffer.from([code >> 8, code & 255]), text]));
      this.#state = 2;
      this.#armClose();
    }
    #received(op, fin, data) {
      if (op === 8) {
        check(data.length !== 1);
        const code = data.length ? data[0]*256 + data[1] : 1005;
        if (data.length) check(codeOK(code));
        const reason = decode(data.subarray(2));
        if (this.#state === 1) this.#frame(8, data);
        this.#state = 2;
        this.#peerClose = {code,reason};
        this.#socket.end();
        this.#armClose();
        return;
      }
      if (op === 9) return this.#frame(10, data);
      if (op === 10) return;
      check((op === 0) === !!this.#opcode);
      if (op) this.#opcode = op;
      this.#size += data.length;
      check(this.#size <= maxMessage && this.#parts.length < 128);
      this.#parts.push(Buffer.from(data));
      if (!fin) return;
      const body = this.#parts.length === 1 ? this.#parts[0] : Buffer.concat(this.#parts);
      const message = this.#opcode === 1 ? decode(body) : body;
      this.#parts = [];
      this.#size = this.#opcode = 0;
      if (this.#state === 1) this.#emit('message', {data:message});
    }
    #read(chunk) {
      if (this.#peerClose || this.#socket.destroyed) return;
      // Snapshot before callbacks and unmask only in private storage. A partial
      // frame holds at most its header, mask and payload between socket reads.
      const end = this.#used + chunk.length;
      let bytes = this.#pending;
      if (!bytes || end > bytes.length) {
        const capacity = Math.max(end, Math.min(maxFrame + 8, this.#used * 2));
        bytes = Buffer.alloc(capacity);
        if (this.#used) bytes.set(this.#pending);
      }
      bytes.set(chunk, this.#used);
      let start = 0;
      if (!this.#state) {
        // Only a delimiter straddling the boundary can start in the old prefix.
        let i = Math.max(0, this.#used - 3);
        while (i+3 < end && !(bytes[i] === 13 && bytes[i+1] === 10 &&
              bytes[i+2] === 13 && bytes[i+3] === 10)) ++i;
        check(i + 4 <= 16384);
        if (i+3 >= end) {
          this.#pending = bytes;
          this.#used = end;
          return;
        }
        const proof = headers(bytes.toString('latin1', 0, i), this.#server, this.#key);
        if (this.#server) this.#socket.write('HTTP/1.1 101 Switching Protocols\r\nConnection: Upgrade\r\n' +
          'Upgrade: websocket\r\nSec-WebSocket-Accept: ' + proof + '\r\n\r\n');
        cancel(this.#timer);
        this.#state = 1;
        const accepted = this.#accepted;
        this.#accepted = undefined;
        if (accepted) accepted(this);
        else this.#emit('open');
        start = i + 4;
      }
      while (!this.#socket.destroyed && !this.#throttled && !this.#peerClose && end - start >= 2) {
        const a = bytes[start], b = bytes[start+1];
        const fin = !!(a&128), op = a&15, mask = !!(b&128);
        let n = b&127, pos = start + 2;
        check(!(a&112) && mask === this.#server && [0,1,2,8,9,10].includes(op));
        check(n !== 127 && (op < 8 || (fin && n <= 125)));
        if (n === 126) {
          if (end - pos < 2) break;
          n = bytes[pos]*256 + bytes[pos+1];
          check(n >= 126);
          pos += 2;
        }
        if (mask) pos += 4;
        if (end < pos+n) break;
        const data = bytes.subarray(pos, pos+n);
        if (mask) for (let i=0; i<n; i++) data[i] ^= bytes[pos-4+i%4];
        this.#received(op, fin, data);
        start = pos + n;
      }
      if (this.#socket.destroyed) return;
      this.#used = this.#peerClose ? 0 : end - start;
      if (!this.#used) this.#pending = undefined;
      else if (bytes.length > maxFrame + 8) this.#pending = Buffer.from(bytes.subarray(start, end));
      else {
        if (start) bytes.copyWithin(0, start, end);
        this.#pending = bytes;
      }
    }
  }
  return {WebSocket};
})
