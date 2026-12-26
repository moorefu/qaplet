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

// Mount inside createDesktop, after its token, authority and origin checks.
// fetch accepts a Web Request, e.g. request => app.fetch(request) with Hono.
export function createDesktopHandler({fetch, snapshot, interval = () => 15000, maxBodyBytes = 512, onClose}) {
  if (typeof fetch !== 'function' || (snapshot !== undefined && typeof snapshot !== 'function') ||
      typeof interval !== 'function' || (onClose !== undefined && typeof onClose !== 'function'))
    throw new TypeError('Expected desktop callbacks');
  if (!Number.isSafeInteger(maxBodyBytes) || maxBodyBytes < 0 || maxBodyBytes > 65536)
    throw new RangeError('Expected a request limit up to 64 KiB');
  const streams = new Set();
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
    const {method, headers} = req;
    const body = await readBody(req, maxBodyBytes);
    if (res.closed) return;
    if (closing || body === null || (body && (method === 'GET' || method === 'HEAD'))) {
      res.statusCode = closing ? 503 : body === null ? 413 : 400;
      return res.end();
    }
    if (snapshot && method === 'GET' && req.url === '/events') return subscribe(res);
    const response = await fetch(new Request('http://' + headers.host + req.url, {method, headers, body}));
    if (res.closed) return;
    // Keep the desktop security headers. No cookies, redirects or CORS
    // permissions from a framework response cross this boundary.
    if (response.status >= 300 && response.status < 400) {
      res.statusCode = 502;
      return res.end();
    }
    const bytes = Buffer.from(await response.arrayBuffer());
    if (res.closed) return;
    res.statusCode = response.status;
    res.setHeader('content-type', response.headers.get('content-type') || 'text/plain');
    res.end(bytes);
  }

  function publish() {
    for (const stream of streams) stream.update();
  }

  async function close(reason) {
    closing = true;
    const errors = [];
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
