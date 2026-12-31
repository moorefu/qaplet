// SPDX-License-Identifier: MIT
import {createHash} from 'node:crypto';
import {createDesktopHandler, RESPONSE_BYTES} from './http.mjs';

const types = new Map(Object.entries({
  html: 'text/html; charset=utf-8', css: 'text/css; charset=utf-8',
  js: 'text/javascript; charset=utf-8', mjs: 'text/javascript; charset=utf-8',
  json: 'application/json', txt: 'text/plain; charset=utf-8',
  png: 'image/png', jpg: 'image/jpeg', jpeg: 'image/jpeg', svg: 'image/svg+xml',
  ico: 'image/x-icon', webp: 'image/webp', gif: 'image/gif', avif: 'image/avif',
  woff: 'font/woff', woff2: 'font/woff2', ttf: 'font/ttf', otf: 'font/otf', wasm: 'application/wasm'
}));

// The request cannot name a file on disk. Desktop already removed its private
// prefix. Keep these names literal, including case, without decoding or resolving.
function validPublicPath(path) {
  return typeof path === 'string' && /^\/[A-Za-z0-9._/-]*$/.test(path) && !path.includes('//') &&
    !path.includes('..') && !path.split('/').includes('.');
}

function interval(value, size) {
  const match = /^bytes=(\d*)-(\d*)$/i.exec(value);
  if (!match || !size) return;
  const [, left, right] = match;
  if (![+left, +right].every(Number.isSafeInteger)) return;
  const start = left ? +left : Math.max(0, size - Number(right));
  const end = left && right ? Math.min(size - 1, +right) : size - 1;
  if (start <= end) return {start, length: end - start + 1};
}

function snapshot(input, etag) {
  if (input instanceof Uint8Array) {
    if (input.byteLength > 1024 * 1024) throw new RangeError('Use openResource for large assets');
    const data = new Uint8Array(input);
    return {data, size: data.length, hash: etag && createHash('sha256').update(data).digest('hex')};
  }
  const info = input?.info;
  if (info?.method !== 'STORE' || !Number.isSafeInteger(info.maxReaders) || info.maxReaders < 1 ||
      !Number.isSafeInteger(info.size) || info.size < 0 ||
      !/^[0-9a-f]{64}$/.test(info.sha256) ||
      typeof input.stream !== 'function' || typeof input.close !== 'function')
    throw new TypeError('Expected bytes or an open STORE reader');
  return {reader: input, size: info.size, hash: info.sha256};
}

// Mount inside createDesktop after application routes. The table owns its
// readers from successful construction through onClose, including startup errors.
export function createStaticHandler({files, spaFallback = false, etag = false}) {
  if (!files || typeof files !== 'object' || Array.isArray(files) ||
      typeof spaFallback !== 'boolean' || typeof etag !== 'boolean')
    throw new TypeError('Expected a static file table and boolean options');
  const table = new Map(), readers = new Map(), other = new Set();
  let copied = 0;
  for (const [path, input] of Object.entries(files)) {
    if (!validPublicPath(path) || path.endsWith('/')) throw new TypeError('Invalid public file path');
    if (input instanceof Uint8Array) copied += input.byteLength;
    if (table.size >= 512 || copied > 4 * 1024 * 1024)
      throw new RangeError('Static file table exceeds its budget');
    const file = snapshot(input, etag);
    if (file.reader && !readers.has(file.reader))
      readers.set(file.reader, {limit: Math.min(2, file.reader.info.maxReaders), transfers: new Set()});
    const ext = path.split('.').pop().toLowerCase();
    table.set(path, {...file, type: types.get(ext) || 'application/octet-stream'});
  }
  if (spaFallback && !table.has('/index.html')) throw new TypeError('SPA requires /index.html');

  // One failure retires every alias. Stop siblings, leaving the failing
  // transport to emit 502 or interrupt its already committed response.
  // Observe cleanup immediately and retain any rejection for onClose.
  function retire(reader, owner, failed) {
    if (!owner.closing) {
      const cleanup = [Promise.resolve().then(() => reader.close())];
      for (const adapter of owner.transfers) {
        if (adapter !== failed) cleanup.push(adapter.onClose());
      }
      owner.closing = Promise.allSettled(cleanup);
    }
    return owner.closing;
  }

  const draining = new Set();
  let closing;
  async function handle(req, res) {
    const {url, method, headers} = req;
    function end(status) {
      res.statusCode = status;
      res.end();
    }
    if (closing) return end(503);
    if (!validPublicPath(url)) return end(400);
    if (method !== 'GET' && method !== 'HEAD') {
      res.setHeader('allow', 'GET, HEAD');
      return end(405);
    }
    if (headers['transfer-encoding'] || Number(headers['content-length'] || 0)) return end(400);
    let file = table.get(url.endsWith('/') ? url + 'index.html' : url);
    if (!file && spaFallback && !url.includes('.') &&
        /(?:^|,)\s*text\/html\s*(?:,|$)/i.test(headers.accept || ''))
      file = table.get('/index.html');
    if (!file) return end(404);
    const {size, reader, data, type, hash} = file;
    const owner = readers.get(reader);
    if (owner?.closing) return end(502);
    // A yielded M7 batch survives socket backpressure even when no read
    // is in flight. Reserve capacity for the entire response, across aliases.
    const slots = method === 'GET' && owner ? owner.transfers : other;
    if (slots !== other && slots.size >= owner.limit) return end(503);
    const tag = etag ? '"' + hash + '"' : undefined;
    res.setHeader('accept-ranges', 'bytes');
    if (tag) {
      res.setHeader('etag', tag);
      const condition = headers['if-none-match'];
      if (condition?.split(',').some(v => [tag, 'W/' + tag, '*'].includes(v.trim())))
        return end(304);
    }
    const partial = method === 'GET' && headers.range !== undefined &&
      (headers['if-range'] === undefined || headers['if-range'] === tag);
    const range = partial ? interval(headers.range, size) : {start: 0, length: size};
    if (!range) {
      res.removeHeader('etag');
      res.setHeader('content-range', 'bytes */' + size);
      return end(416);
    }
    const {start, length} = range;
    if (length > RESPONSE_BYTES) {
      res.removeHeader('etag');
      return end(413);
    }
    if (partial) res.setHeader('content-range', 'bytes ' + start + '-' + (start + length - 1) + '/' + size);

    // Use the shared adapter for write admission, drain, peer cancellation
    // and framing. Only this trusted code can attach range and entity headers.
    // The HTTP adapter can finish on disconnect while a pending next()
    // still owns a batch and return() is queued. Start tracking only when
    // the generator is entered. Unstarted requests have nothing to drain.
    let drained;
    async function* stream(signal) {
      let finish;
      drained = new Promise(resolve => { finish = resolve; });
      draining.add(drained);
      try { yield* reader.stream(start, length, {signal}); }
      catch (error) {
        if (error?.code === 'ERR_QAPLET_RESOURCE_INTEGRITY') retire(reader, owner, adapter);
        if (!res.closed && !res.headersSent) {
          res.removeHeader('content-range');
          res.removeHeader('etag');
        }
        throw error;
      } finally { finish(); }
    }
    const adapter = createDesktopHandler({
      fetch({signal}) {
        return {status: partial ? 206 : 200,
          headers: {'content-type': type, 'content-length': String(length)},
          body: method === 'HEAD' ? null : reader ? stream(signal) : data.subarray(start, start + length)};
      }
    });
    slots.add(adapter);
    try { await adapter.handle(req, res); }
    finally {
      if (drained) {
        await drained;
        draining.delete(drained);
      }
      slots.delete(adapter);
    }
  }

  function onClose() {
    return closing ??= (async () => {
      const results = await Promise.all([
        Promise.allSettled(Array.from(other, adapter => adapter.onClose())),
        ...Array.from(readers, ([reader, owner]) => retire(reader, owner))
      ]);
      // The transport signals cancellation without waiting on custom iterators.
      // Keep ownership until every started STORE generator has unwound.
      await Promise.all(draining);
      const failures = results.flat().filter(r => r.status === 'rejected').map(r => r.reason);
      if (failures.length) throw new AggregateError(failures, 'Static cleanup failed');
    })();
  }
  return {handle, onClose};
}