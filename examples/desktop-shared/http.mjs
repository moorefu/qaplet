// SPDX-License-Identifier: MIT
import {Buffer} from 'node:buffer';

function readBody(req, limit) {
  return new Promise((resolve, reject) => {
    let data, size = 0;
    req.on('data', chunk => {
      size += chunk.length;
      if (size > limit) return;
      data ??= Buffer.alloc(limit);
      data.set(chunk, size - chunk.length);
    });
    req.once('aborted', () => reject(new Error('Request aborted')));
    req.once('end', () => resolve(size > limit ? null : size ? data.subarray(0, size) : undefined));
  });
}

// ServerResponse bounds one write independently of the total stream. Socket
// admission snapshots the visible range, so the producer may reuse it only
// after this adapter requests the next chunk.
const WRITE_BYTES = 64 * 1024;
export const RESPONSE_BYTES = 256 * 1024 * 1024;

function source(body) {
  if (body == null || body instanceof Uint8Array) return null;
  if (typeof body.getReader === 'function') {
    const reader = body.getReader();
    return {next: () => reader.read(), cancel: () => reader.cancel(), release: () => reader.releaseLock()};
  }
  const iterator = body[Symbol.asyncIterator]();
  return {next: () => iterator.next(), cancel: () => iterator.return?.()};
}

function discard(stream) {
  if (!stream) return;
  // A custom iterator may block in next(). Signal cancellation and observe
  // return() without delaying transport shutdown indefinitely.
  try { Promise.resolve(stream.cancel()).catch(() => {}); } catch {}
  stream.release?.();
}

function representation(response, data, res) {
  const status = response.status;
  // Only representation type and validated length cross this boundary.
  // Desktop owns policy and session headers, HTTP owns transfer framing.
  if (!Number.isInteger(status) || status < 200 || status > 599 ||
      (status >= 300 && status < 400)) throw new TypeError('Invalid desktop status');
  const headers = response.headers instanceof Headers ? response.headers : new Headers(response.headers);
  if ((status === 204 || status === 205) && data != null &&
      !(data instanceof Uint8Array && data.byteLength === 0))
    throw new TypeError('Unexpected response body');
  const encoding = headers.get('content-encoding');
  // Fetch exposes decoded bytes with the original gzip wire headers.
  // Other producers must supply an identity representation.
  const decoded = response instanceof Response && response.url && /^gzip$/i.test(encoding);
  if (encoding && !decoded && !/^identity$/i.test(encoding))
    throw new TypeError('Unsupported desktop encoding');
  const length = decoded ? null : headers.get('content-length');
  if (length !== null && (!/^\d+$/.test(length) || status === 204 ||
      (status === 205 && +length !== 0))) throw new TypeError('Invalid length');
  if (+length > RESPONSE_BYTES) throw new RangeError('Response too large');
  res.statusCode = status;
  res.setHeader('content-type', headers.get('content-type') || 'text/plain');
  if (length !== null) res.setHeader('content-length', length);
  return length === null ? null : Number(length);
}

async function respond(req, res, fetch, body, active) {
  const controller = new AbortController();
  const {signal} = controller;
  let pending, stream, response, data, length, complete = false;
  function abort() {
    if (signal.aborted || res.writableFinished) return;
    pending?.(new Error('Desktop response interrupted'));
    controller.abort();
  }

  // At most one fetch, read or drain is outstanding. Racing every read
  // against the same Promise would retain all its reactions until close.
  async function wait(operation) {
    try {
      const result = await new Promise((resolve, reject) => {
        pending = reject;
        Promise.resolve(operation).then(resolve, reject);
        if (signal.aborted) reject(new Error('Desktop response interrupted'));
      });
      if (signal.aborted) throw new Error('Desktop response interrupted');
      return result;
    } finally { pending = undefined; }
  }

  async function open(request) {
    const value = fetch(request);
    response = typeof value?.then === 'function' ? await value : value;
    if (response.bodyUsed) throw new TypeError('Body already used');
    data = response.body;
    const reader = source(data);
    // A handler that ignored request.signal may resolve after disconnect.
    if (signal.aborted) return discard(reader);
    stream = reader;
    length = representation(response, data, res);
    if (data instanceof Uint8Array && req.method !== 'HEAD') {
      if (data.byteLength > RESPONSE_BYTES) throw new RangeError('Response too large');
      if (length !== null && length !== data.byteLength) throw new TypeError('Length mismatch');
      // Unlike a stream there is no next() handshake for producer reuse.
      data = new Uint8Array(data);
    }
  }

  async function until(event, start) {
    let resume;
    try {
      await wait(new Promise(resolve => {
        resume = resolve;
        res.once(event, resume);
        start?.();
      }));
    } finally { res.off(event, resume); }
  }

  // end() only queues the final write. ServerResponse sets writableFinished
  // before finish, then emits close even on a successful transport.
  const finish = data => until('finish', () => res.end(data));

  active.add(abort);
  res.once('close', abort);
  res.once('error', abort);
  try {
    const request = new Request('http://' + req.headers.host + req.url,
      {method: req.method, headers: req.headers, body, signal});
    await wait(open(request));
    if (req.method === 'HEAD' || res.statusCode === 204 || res.statusCode === 205) {
      await finish();
      return;
    }
    let sent = 0, last;
    for (;;) {
      const part = stream ? await wait(stream.next()) : {value: data, done: data == null};
      if (part.done) break;
      const bytes = part.value;
      if (!(bytes instanceof Uint8Array)) throw new TypeError('Expected response bytes');
      sent += bytes.byteLength;
      if (sent > RESPONSE_BYTES) throw new RangeError('Response too large');
      if (length !== null && sent > length) throw new TypeError('Length mismatch');
      for (let i = 0; i < bytes.byteLength; i += WRITE_BYTES) {
        const chunk = bytes.byteLength <= WRITE_BYTES ? bytes : bytes.subarray(i, i + WRITE_BYTES);
        // A fixed-size response looks complete as soon as its last byte
        // arrives. Confirm EOF first. The producer may reuse its view.
        if (stream && sent === length && i + WRITE_BYTES >= bytes.byteLength) {
          last = new Uint8Array(chunk);
        } else if (!res.write(chunk)) await until('drain');
        if (signal.aborted) return;
      }
      if (!stream) break;
    }
    if (length !== null && sent !== length) throw new TypeError('Length mismatch');
    if (last && !res.write(last)) await until('drain');
    await finish();
    complete = true;
  } catch (error) {
    // A partial response must never receive a successful chunk terminator
    // or a second status line. Close the transport to expose truncation.
    if (res.closed) return;
    if (signal.aborted || res.headersSent) {
      res.socket.destroy();
      return;
    }
    if (!response) throw error; // Desktop handles application failures.
    res.removeHeader('content-length');
    res.statusCode = 502;
    res.setHeader('content-type', 'text/plain');
    await finish(error instanceof RangeError ? 'Desktop response exceeds a limit' : 'Invalid desktop response');
  } finally {
    active.delete(abort);
    res.off('close', abort);
    res.off('error', abort);
    if (complete) stream?.release?.();
    else discard(stream);
  }
}

// Mount inside createDesktop, after its token, authority and origin checks.
// fetch accepts a Web Request, e.g. request => app.fetch(request) with Hono.
export function createDesktopHandler({fetch, snapshot, interval = () => 15000, maxBodyBytes = 512, onClose}) {
  if (typeof fetch !== 'function' || (snapshot !== undefined && typeof snapshot !== 'function') ||
      typeof interval !== 'function' || (onClose !== undefined && typeof onClose !== 'function'))
    throw new TypeError('Expected desktop callbacks');
  if (!Number.isSafeInteger(maxBodyBytes) || maxBodyBytes < 0 || maxBodyBytes > 65536)
    throw new RangeError('Expected a request limit up to 64 KiB');
  const streams = new Set();
  const active = new Set();
  let closing = false;

  // A slow subscriber has at most one pending write. On drain, send the
  // current snapshot rather than replaying a queue of stale progress.
  function subscribe(res) {
    res.setHeader('content-type', 'text/event-stream');
    let timer, blocked = false;
    function retire() {
      clearTimeout(timer);
      streams.delete(stream);
    }
    const stream = {
      update() {
        if (blocked || closing || res.closed || !streams.has(stream)) return;
        clearTimeout(timer);
        try {
          const delay = interval();
          if (!Number.isInteger(delay) || delay < 100 || delay > 60000)
            throw new RangeError('Invalid event interval');
          if (res.write('data: ' + JSON.stringify(snapshot()) + '\n\n')) {
            timer = setTimeout(stream.update, delay);
          } else {
            blocked = true;
            res.once('drain', () => { blocked = false; stream.update(); });
          }
        } catch {
          retire();
          if (!res.closed) res.end();
        }
      },
      end() {
        retire();
        if (!res.closed) res.end('event: closed\ndata: {}\n\n');
      }
    };
    res.once('close', retire);
    streams.add(stream);
    stream.update();
  }

  async function handle(req, res) {
    const {method} = req;
    const body = await readBody(req, maxBodyBytes);
    if (res.closed) return;
    if (closing || body === null || (body && (method === 'GET' || method === 'HEAD'))) {
      res.statusCode = closing ? 503 : body === null ? 413 : 400;
      return res.end();
    }
    if (snapshot && method === 'GET' && req.url === '/events') return subscribe(res);
    return respond(req, res, fetch, body, active);
  }

  function publish() {
    for (const stream of streams) stream.update();
  }

  async function close(reason) {
    closing = true;
    const errors = [];
    for (const abort of active) abort();
    for (const stream of streams) {
      try { stream.end(); }
      catch (error) { errors.push(error); }
    }
    try { await onClose?.(reason); }
    catch (error) { errors.push(error); }
    if (errors.length === 1) throw errors[0];
    if (errors.length) throw new AggregateError(errors, 'Desktop cleanup failed');
  }

  return {handle, onClose: close, publish};
}
