// SPDX-License-Identifier: MIT
// Launch only with scripts/desktop/check_static.py. Never copy the ticket to logs.
import {createDesktop} from 'qaplet:desktop';
import {openResource} from 'qaplet:fs';
import {resourceUsage} from 'qaplet:runtime';
import process from 'node:process';
import {EventEmitter} from 'node:events';
import index from './asset-index.mjs';
import {createStaticHandler} from './static.mjs';

if (!process.argv.includes('--private-pipe')) throw Error('Use scripts/desktop/check_static.py');
const initial = resourceUsage();
const embedded = await openResource(index, 'data');
const failClose = process.argv.includes('--fail-close');
const fault = Error('Injected close failure');
let external, site, observed = 0;
async function closeSite() {
  try { await site?.onClose(); }
  catch (error) {
    if (!failClose || error.errors?.length !== 1 || error.errors[0] !== fault) throw error;
    observed++;
  }
}
try {
  external = await openResource(index.sidecar, 'data');
  const html = new TextEncoder().encode('<title>Desktop</title>');
  for (const path of ['relative', '/dir/', '/a//b', '/.', '/a/../b', '/a%20b', '/a?b', '/a\\b']) {
    let rejected = false;
    try { createStaticHandler({files: {[path]: html}}); }
    catch (error) { rejected = error instanceof TypeError; }
    if (!rejected) throw Error('Invalid public path accepted');
  }
  for (const [count, data] of [[513, html], [5, new Uint8Array(1024 * 1024)]]) {
    const files = {};
    for (let i = 0; i < count; i++) files['/file' + i] = data;
    let rejected = false;
    try { createStaticHandler({files}); }
    catch (error) { rejected = error instanceof RangeError; }
    if (!rejected) throw Error('Static table limit ignored');
  }
  // Hold one response across both async operations. Real M7 reads and socket
  // cancellation still take place. Control messages release each barrier.
  let phase = 'idle', aborted = false, release, retired = false;
  function barrier(name) {
    phase = name;
    return new Promise(resolve => { release = resolve; });
  }
  const reader = {
    info: external.info,
    stream(start, length, options) {
      const source = external.stream(start, length, options);
      if (start !== 111 || phase !== 'idle') return source;
      options.signal.addEventListener('abort', () => { aborted = true; }, {once: true});
      let first = true;
      return {
        [Symbol.asyncIterator]() { return this; },
        async next() {
          const part = await source.next();
          if (!first) await barrier('next');
          first = false;
          return part;
        },
        async return() {
          await barrier('return');
          const result = await source.return();
          phase = 'done';
          return result;
        }
      };
    },
    async close() {
      await external.close();
      if (failClose) throw fault;
    }
  };
  site = createStaticHandler({
    files: {'/index.html': html, '/sub/index.html': html, '/site.css': new Uint8Array(),
      '/font.woff': html, '/app.json': html, '/photo.webp': html, '/icon.svg': html,
      '/bundle.js': new Uint8Array(65537).fill(42), '/app.js': embedded, '/data.bin': reader, '/alias.bin': reader},
    spaFallback: true, etag: true
  });
  // A closed response while waiting for the request body never enters the
  // generator. Its reservation must be available to both real transfers.
  const before = external.resourceUsage().reads;
  const req = Object.assign(new EventEmitter(), {method: 'GET', headers: {}, url: '/alias.bin'});
  const stopped = site.handle(req, {setHeader() {}, closed: true});
  req.emit('end');
  await stopped;
  if (external.resourceUsage().reads !== before) throw Error('Unexpected read after close');
  html.fill(0);
  const plain = createStaticHandler({files: {'/index.html': html}});
  let blocked = 0, active = 0, leaked = 0, peakExternal = 0;
  const sending = new Set();
  function snapshot() {
    return {phase, aborted, retired, blocked, active, leaked, observed, peakExternal, externalStreams: sending.size,
      queue: Number(resourceUsage().socketQueuedBytes),
      embedded: embedded.resourceUsage(), external: external.resourceUsage()};
  }
  const session = await createDesktop({
    mode: 'headless',
    async onClose() { await Promise.all([plain.onClose(), closeSite()]); },
    async handle(req, res) {
      if (req.method === 'POST' && req.url === '/close') {
        res.end();
        session.close();
        return;
      }
      if (req.method === 'POST' && req.url === '/retire') {
        site.onClose().then(() => { retired = true; });
        return res.end();
      }
      if (req.method === 'POST' && req.url === '/release' && release) {
        release();
        release = undefined;
        return res.end();
      }
      if (req.url === '/stats') return res.end(JSON.stringify(snapshot()));
      if (req.url.startsWith('/plain/')) {
        req.url = req.url.slice(6);
        return plain.handle(req, res);
      }
      const closes = res.listenerCount('close');
      const write = res.write.bind(res);
      res.write = chunk => {
        if ((req.url === '/data.bin' || req.url === '/alias.bin') && res.statusCode < 300) {
          sending.add(res);
          peakExternal = Math.max(peakExternal, sending.size);
        }
        const ready = write(chunk);
        if (!ready) ++blocked;
        return ready;
      };
      ++active;
      try { await site.handle(req, res); }
      finally {
        sending.delete(res);
        --active;
        if (res.listenerCount('close') > closes) ++leaked;
        leaked += res.listenerCount('drain') + res.listenerCount('error');
      }
    }
  });
  console.log(session.url);
  await session.done;
  const final = snapshot();
  if (final.active || final.externalStreams || final.leaked || final.queue || initial.networkSockets !== resourceUsage().networkSockets)
    throw Error('Desktop cleanup failed');
  console.log(JSON.stringify(final));
} finally {
  await closeSite();
  if (!site) await Promise.all([embedded.close(), external?.close()]);
}