// SPDX-License-Identifier: MIT
import process from 'node:process';
import {createDesktopHandler} from './http.mjs';
import {readFileSync} from 'node:fs';
import {URL} from 'node:url';
import {resourceUsage} from 'qaplet:runtime';
import {createDesktop} from 'qaplet:desktop';
import {Hono} from 'hono';
import {readSettings, saveSettings, valid} from './settings.mjs';

const mode = process.argv.find(s => s.startsWith('--mode='))?.slice(7) || 'desktop';
const browserPath = process.argv.find(s => s.startsWith('--browser='))?.slice(10);
const app = new Hono();
const started = performance.now();
const logs = [];
let settings = readSettings();
let session, task, completed = 0, closing = false;

function log(message) {
  logs.unshift(Math.floor((performance.now() - started) / 1000) + 's  ' + message);
  if (logs.length > 8) logs.pop();
}
function snapshot() {
  const usage = {};
  for (const [key, count] of Object.entries(resourceUsage())) usage[key] = String(count);
  return {usage, platform: process.platform, arch: process.arch, versions: process.versions,
    settings, uptimeMs: Math.floor(performance.now() - started), running: !!task, completed, logs};
}
function stopTask() {
  if (task) clearInterval(task);
  task = undefined;
}
function shutdown() {
  if (closing) return;
  closing = true;
  stopTask();
}

for (const [route, name, type] of [
  ['/', 'index.html', 'text/html'],
  ['/console.css', 'console.css', 'text/css'],
  ['/console.js', 'console.js', 'text/javascript']
]) {
  const bytes = readFileSync(new URL('./' + name, import.meta.url));
  app.get(route, () => new Response(bytes, {headers: {'content-type': type + '; charset=utf-8'}}));
}
app.get('/config', c => c.json(settings));
app.get('/diagnostics', c => c.json(snapshot()));
app.put('/config', async c => {
  if (c.req.header('content-type')?.split(';')[0] !== 'application/json')
    return c.json({error: 'Expected JSON'}, 415);
  let value;
  try { value = JSON.parse(await c.req.text()); } catch {}
  if (!valid(value)) return c.json({error: 'Use 1–32 letters, digits, spaces, dots, _ or -.'}, 400);
  if (closing) return c.json({error: 'Shutting down'}, 503);
  saveSettings(value);
  settings = value;
  log('Saved settings');
  publish();
  return c.json(settings);
});
app.post('/start', c => {
  if (!task) {
    completed = 0;
    task = setInterval(() => {
      ++completed;
      if (completed === 30) {
        stopTask();
        log('Finished 30 steps');
      }
      publish();
    }, 1000);
    log('Started 30-second task');
    publish();
  }
  return c.json(snapshot());
});
app.post('/stop', c => {
  if (task) {
    stopTask();
    log('Stopped at step ' + completed);
    publish();
  }
  return c.json(snapshot());
});
app.post('/shutdown', c => {
  shutdown();
  return c.json({closing: true});
});

const {handle, onClose, publish} = createDesktopHandler({
  fetch: request => app.fetch(request), snapshot,
  interval: () => settings.interval * 1000,
  onClose: shutdown
});

async function dispatch(req, res) {
  try { await handle(req, res); }
  finally {
    // A disconnected shutdown requester may never receive finish.
    if (closing) session?.close();
  }
}

log('Console ready');
session = await createDesktop({mode, browserPath, handle: dispatch, onClose, heartbeat: true,
  required: process.argv.includes('--required')});
if (!session) {
  console.log(JSON.stringify(snapshot()));
} else {
  // The launch URL grants access. Print only when the user needs to open it.
  if (session.mode === 'headless') console.log(session.url);
  else console.log(JSON.stringify({address: session.address, mode: session.mode, browser: session.browser}));
  if (closing) session.close();
  await session.done;
  console.log('closed');
}
