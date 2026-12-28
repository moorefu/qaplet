// SPDX-License-Identifier: MIT
// Only the private pipe in scripts/desktop/check_large.py reads stdout.
import {createDesktop} from 'qaplet:desktop';
import {resourceUsage} from 'qaplet:runtime';
import {URL} from 'node:url';
import process from 'node:process';
import {createDesktopHandler} from '../../../examples/desktop-shared/http.mjs';

if (!process.argv.includes('--private-pipe')) throw Error('Use scripts/desktop/check_large.py');
const before = resourceUsage();
const stats = {active: 0, leaked: 0, aborted: 0, returned: 0, blocked: 0, queuePeak: 0, ticks: 0};
const timer = setInterval(() => ++stats.ticks, 10);
function snapshot() {
  const {networkSockets, socketQueuedBytes, enginePeakBytes} = resourceUsage();
  return {...stats, sockets: Number(networkSockets), queue: Number(socketQueuedBytes), peak: Number(enginePeakBytes)};
}

async function* chunks(size, signal) {
  // Reuse an offset view larger than a single write. No 64 MiB allocation.
  const block = new Uint8Array(131079).fill(65);
  try {
    while (size) {
      const count = Math.min(131073, size);
      yield block.subarray(3, 3 + count);
      size -= count;
    }
  } finally {
    if (signal.aborted) ++stats.returned;
  }
}

const byte = new Uint8Array([65]);
async function* broken() {
  yield byte;
  throw Error('source failed');
}

const adapter = createDesktopHandler({
  async fetch(request) {
    const path = new URL(request.url).pathname;
    request.signal?.addEventListener('abort', () => ++stats.aborted, {once: true});
    if (path === '/stats') return new Response(JSON.stringify(snapshot()));
    if (path === '/small') return new Response('A');
    if (path === '/utf8') return new Response('A'.repeat(65535) + '\u6c49\ud83d\ude42');
    if (path === '/echo') return new Response(await request.text());
    if (path === '/empty') return new Response(null, {status: 204});
    if (path === '/redirect') return new Response(null, {status: 302, headers: {location: '/'}});
    if (path === '/headers') return new Response('A', {headers: {
      'set-cookie': 'unsafe', 'access-control-allow-origin': '*', 'content-security-policy': 'unsafe'
    }});
    if (path === '/error') throw Error('handler failed');
    if (path === '/extra') return {status: 200, headers: {'content-length': '1'},
      body: (async function* () { yield byte; yield byte; })()};
    if (path === '/broken') return {status: 200, body: broken()};
    if (path === '/pending') return {status: 200, body: {
      [Symbol.asyncIterator]() { return this; },
      next() { return new Promise(() => {}); },
      return() { ++stats.returned; }
    }};
    const [, framing, digits] = path.split('/');
    if (framing === 'invalid') return new Response(byte, {headers: {'content-length': digits}});
    const size = Number(digits);
    if (!['fixed', 'chunks'].includes(framing) || !Number.isSafeInteger(size) || size < 0 || size > 67108864)
      return new Response(null, {status: 404});
    const headers = framing === 'fixed' ? {'content-length': digits} : {};
    if (size <= 1381552) return new Response(new Uint8Array(size).fill(65), {headers});
    return {status: 200, headers, body: chunks(size, request.signal)};
  }
});

const session = await createDesktop({
  mode: 'headless', onClose: adapter.onClose,
  async handle(req, res) {
    if (req.method === 'POST' && req.url === '/close') {
      res.end();
      session.close();
      return;
    }
    const closes = res.listenerCount('close');
    const write = res.write.bind(res);
    res.write = chunk => {
      const ready = write(chunk);
      if (!ready) {
        ++stats.blocked;
        stats.queuePeak = Math.max(stats.queuePeak, Number(resourceUsage().socketQueuedBytes));
      }
      return ready;
    };
    ++stats.active;
    try { await adapter.handle(req, res); }
    finally {
      --stats.active;
      if (res.listenerCount('close') > closes) ++stats.leaked;
      stats.leaked += res.listenerCount('drain') + res.listenerCount('error');
    }
  }
});
console.log(session.url);
await session.done;
clearInterval(timer);
const final = snapshot();
console.log(JSON.stringify(final));
if (final.active || final.leaked || final.queue || final.sockets !== Number(before.networkSockets))
  throw Error('Desktop cleanup failed');
