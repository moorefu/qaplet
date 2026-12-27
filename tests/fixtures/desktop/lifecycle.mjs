// SPDX-License-Identifier: MIT
// Opt-in real browser probe. The lease test intentionally sends no heartbeat.
import {createDesktop} from 'qaplet:desktop';
import process from 'node:process';

const arg = key => process.argv.find(s => s.startsWith('--' + key + '='))?.split('=')[1];
const id = arg('id');
if (!/^[a-z0-9-]+$/.test(id)) throw new Error('Expected a trial ID');
let reason, ready = false;
const started = performance.now();
const session = await createDesktop({
  required: true,
  browserPath: arg('browser'),
  heartbeat: true,
  onClose(cause) {
    if (reason) throw new Error('Duplicate close callback');
    reason = cause;
  },
  handle(req, res) {
    if (req.url === '/') {
      res.setHeader('content-type', 'text/html');
      res.end('<!doctype html><title>Starting</title><h1>Qaplet Desktop</h1>' +
        '<p>Local lifecycle test &middot; ' + id + '</p><script src="ready.js"></script>');
    } else if (req.url === '/ready.js') {
      res.setHeader('content-type', 'text/javascript');
      res.end("fetch('ready', {method:'POST'}).then(r => { if (r.ok) document.title='Qaplet " + id + "'; });");
    } else if (req.url === '/ready' && req.method === 'POST') {
      ready = true;
      res.end('ready');
    } else {
      res.statusCode = 404;
      res.end();
    }
  }
});
const opened = performance.now();
console.log(JSON.stringify({address: session.address, browser: session.browser, mode: session.mode}));
const timer = arg('action') === 'close' ? setTimeout(() => { session.close(); }, 12000) : null;
await session.done;
if (timer) clearTimeout(timer);
if (!ready || !reason) throw new Error('Missing renderer or callback');
console.log(JSON.stringify({reason, ready, startupMs: opened - started, elapsedMs: performance.now() - opened}));
