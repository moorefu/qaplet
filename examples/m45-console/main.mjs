// SPDX-License-Identifier: MIT
import {readFileSync} from 'node:fs';
import process from 'node:process';
import {URL} from 'node:url';
import {resourceUsage} from 'qaplet:runtime';
import {Hono} from 'hono';
import {createLocalServer, streamResponse} from './adapter.mjs';
import {readSettings, saveSettings, valid} from './settings.mjs';

const app = new Hono();
const started = performance.now();
const asset = name => readFileSync(new URL(name, import.meta.url));
const sample = asset('./sample.csv');
let settings = readSettings();
let host, origin;
let closing = false;

app.use('*', async (c, next) => {
  const header = name => c.req.header(name);
  const from = header('origin');
  const site = header('sec-fetch-site');
  const read = ['GET', 'HEAD'].includes(c.req.method);
  const localOrigin = from === origin || (read && from === undefined);
  const localSite = site === undefined || site === 'none' || site === 'same-origin';
  if (header('host') !== host || !localOrigin || !localSite)
    return c.json({error: 'Local requests only'}, 403);
  if (closing) return c.json({error: 'Closing'}, 503);
  await next();
  const headers = c.res.headers;
  headers.set('cache-control', 'no-store');
  headers.set('content-security-policy',
    "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'");
  headers.set('cross-origin-resource-policy', 'same-origin');
  headers.set('x-content-type-options', 'nosniff');
});

for (const [route, file, type] of [
  ['/', 'index.html', 'text/html'],
  ['/console.css', 'console.css', 'text/css'],
  ['/console.js', 'console.js', 'text/javascript']
]) {
  const bytes = asset('./' + file);
  app.get(route, () => new Response(bytes, {
    headers: {'content-type': type + '; charset=utf-8'}
  }));
}

app.get('/config', c => {
  settings = readSettings();
  return c.json(settings);
});
app.put('/config', async c => {
  if (c.req.header('content-type')?.split(';')[0] !== 'application/json')
    return c.json({error: 'Expected JSON'}, 415);
  const body = await c.req.text();
  if (body.length > 512) return c.json({error: 'Settings too large'}, 413);
  let value;
  try { value = JSON.parse(body); } catch {}
  if (!valid(value))
    return c.json({error: 'Use 1–32 letters, digits, spaces, dots, _ or - and a listed interval.'}, 400);
  if (closing) return c.json({error: 'Closing'}, 503);
  saveSettings(value);
  settings = value;
  wakeStreams();
  return c.json(settings);
});

function snapshot() {
  const usage = {};
  for (const [key, count] of Object.entries(resourceUsage())) usage[key] = String(count);
  return {usage, platform: process.platform, arch: process.arch, settings,
    uptimeMs: Math.floor(performance.now() - started), sampleBytes: sample.length};
}
app.get('/diagnostics', c => c.json(snapshot()));

// Keep only one timer per waiting stream. The adapter awaits socket drain
// before pulling again, so slow readers never accumulate a sample queue.
const waiting = new Set();
function pause(ms) {
  return new Promise(resolve => {
    const timer = setTimeout(wake, ms);
    function wake() {
      clearTimeout(timer);
      waiting.delete(wake);
      resolve();
    }
    waiting.add(wake);
  });
}
function wakeStreams() {
  for (const wake of waiting) wake();
}

async function* events() {
  while (!closing) {
    yield 'data: ' + JSON.stringify(snapshot()) + '\n\n';
    if (!closing) await pause(settings.interval * 1000);
  }
  yield 'event: closed\ndata: {}\n\n';
}
app.get('/events', c => streamResponse(c.req.method === 'HEAD' ? [] : events(), {
  headers: {'content-type': 'text/event-stream'}
}));

// Pace the offline fixture so the browser can display actual bytes received.
async function* download() {
  for (let offset = 0; offset < sample.length; offset += 256) {
    if (offset) await new Promise(resolve => setTimeout(resolve, 100));
    yield sample.subarray(offset, offset + 256);
  }
}
app.get('/sample.csv', c => streamResponse(c.req.method === 'HEAD' ? [] : download(), {
  headers: {'content-type': 'text/csv', 'x-sample-bytes': String(sample.length),
    'content-disposition': 'attachment; filename="sample.csv"'}
}));

const server = createLocalServer(app.fetch);
const clients = new Set();
server.on('connection', socket => {
  clients.add(socket);
  socket.once('close', () => clients.delete(socket));
});
app.post('/shutdown', c => {
  closing = true;
  const deadline = setTimeout(() => {
    for (const socket of clients) socket.destroy();
  }, 4000);
  server.close(() => {
    clearTimeout(deadline);
    console.log('closed');
  });
  wakeStreams();
  return c.json({draining: true});
});
app.notFound(c => c.json({error: 'Not found'}, 404));
app.onError((error, c) => {
  console.error(String(error));
  return c.json({error: 'Operation failed. Check the console terminal.'}, 500);
});

await new Promise((resolve, reject) => {
  server.on('error', reject);
  server.listen(0, '127.0.0.1', resolve);
});
host = '127.0.0.1:' + server.address().port;
origin = 'http://' + host;
process.stdout.write(origin + '\n');
