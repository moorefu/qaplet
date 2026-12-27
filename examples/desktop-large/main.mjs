// SPDX-License-Identifier: MIT
import {Buffer} from 'node:buffer';
import {readFileSync} from 'node:fs';
import process from 'node:process';
import {URL} from 'node:url';
import {createDesktop} from 'qaplet:desktop';
import {createDesktopHandler} from './http.mjs';
import {series} from './samples.mjs';

const assets = new Map();
for (const [path, name, type] of [
  ['/', 'index.html', 'text/html'], ['/panel.js', 'panel.js', 'text/javascript'],
  ['/style.css', 'style.css', 'text/css']
]) {
  const bytes = readFileSync(new URL('./' + name, import.meta.url));
  assets.set(path, () => new Response(bytes, {headers: {
    'content-type': type + '; charset=utf-8', 'content-length': String(bytes.byteLength)
  }}));
}

async function* samples(signal) {
  for (const block of series()) {
    if (signal.aborted) return;
    yield Buffer.from(block);
  }
}

let closing = false;
const adapter = createDesktopHandler({
  fetch(request) {
    const path = new URL(request.url).pathname;
    if (request.method === 'POST' && path === '/close') {
      closing = true;
      return new Response(null, {status: 204});
    }
    if (request.method !== 'GET') return new Response(null, {status: 405});
    if (path === '/api/samples') return {status: 200, headers: {'content-type': 'application/json'},
      body: samples(request.signal)};
    return assets.get(path)?.() ?? new Response(null, {status: 404});
  }
});

const headless = process.argv.includes('--private-pipe');
let session;
session = await createDesktop({
  mode: headless ? 'headless' : 'desktop', required: !headless, heartbeat: true,
  browserPath: process.argv.find(s => s.startsWith('--browser='))?.slice(10),
  async handle(req, res) {
    try { await adapter.handle(req, res); }
    finally { if (closing) session?.close(); }
  },
  onClose: adapter.onClose
});
// Only the local validation harness requests a launch credential on its pipe.
if (headless) console.log(session.url);
if (closing) session.close();
await session.done;
