// SPDX-License-Identifier: MIT
import {EventEmitter} from 'node:events';
import {createServer} from 'node:http';
import zlib from 'node:zlib';
import {createDesktopHandler} from '../../../examples/desktop-shared/http.mjs';

// Control the gap between end() and the socket callback deterministically.
async function exercise(make, event = 'finish', reuse) {
  let signal, settled, aborted, bytes = 0, intact = true, destroyed = false;
  const transport = new Promise(resolve => { settled = resolve; });
  const headers = new Map();
  const adapter = createDesktopHandler({
    fetch(request) {
      signal = request.signal;
      return make();
    }
  });
  const req = Object.assign(new EventEmitter(), {url: '/', method: 'GET', headers: {host: '127.0.0.1'}});
  const res = Object.assign(new EventEmitter(), {
    statusCode: 200,
    socket: {destroy() { destroyed = true; settled(); }},
    setHeader: (key, value) => headers.set(key, value),
    removeHeader: key => headers.delete(key),
    write(chunk) {
      this.headersSent = true;
      if (!chunk.every(b => b === 65)) intact = false;
      bytes += chunk.length;
      if (reuse && bytes === 65536) {
        reuse.fill(66);
        setTimeout(() => this.emit('drain'), 1);
        return false;
      }
      return true;
    },
    end() {
      this.headersSent = this.writableEnded = true;
      setTimeout(() => {
        if (event === 'finish') {
          this.writableFinished = true;
          this.emit('finish');
        } else if (event === 'shutdown') {
          adapter.onClose('close');
        } else if (event === 'error') {
          this.emit('error', new Error('transport'));
        }
        if (event !== 'close') aborted = signal.aborted;
        this.closed = true;
        this.emit('close');
        if (event === 'close') aborted = signal.aborted;
        settled();
      }, 1);
    }
  });
  res.on('error', () => {});
  const handled = adapter.handle(req, res);
  req.emit('end');
  await Promise.all([handled, transport]);
  const clean = !res.listenerCount('drain') && !res.listenerCount('finish') &&
    !res.listenerCount('close') && res.listenerCount('error') === 1;
  return {status: res.statusCode, bytes, intact, aborted, clean, destroyed, headers};
}

const results = {};
const view = new Uint8Array(131080).fill(65).subarray(3, 131077);
const snapshot = await exercise(() => ({status: 200, body: view}), 'finish', view);
results.snapshot = snapshot.intact && snapshot.bytes === view.length && snapshot.clean && !snapshot.destroyed;
for (const event of ['finish', 'close', 'error', 'shutdown']) {
  const row = await exercise(() => new Response('A'), event);
  results[event] = row.aborted === (event !== 'finish') && row.clean && row.bytes === 1;
}
for (const status of [204, 205]) {
  const row = await exercise(() => ({status, body: new Uint8Array([65])}));
  results[status] = row.status === 502 && row.clean;
}

// Qaplet Fetch decodes the body while keeping the upstream wire headers.
const encoded = zlib.gzipSync(new Uint8Array(65537).fill(65));
const server = createServer((req, res) => {
  res.setHeader('content-encoding', 'gzip');
  res.setHeader('content-length', String(encoded.length));
  res.setHeader('set-cookie', 'private');
  res.end(encoded);
});
await new Promise((resolve, reject) => {
  server.on('error', reject);
  server.listen(0, '127.0.0.1', resolve);
});
try {
  const row = await exercise(() => fetch('http://127.0.0.1:' + server.address().port));
  results.gzip = row.status === 200 && !row.destroyed && row.intact && row.bytes === 65537 && row.clean &&
    !row.headers.has('content-encoding') && !row.headers.has('content-length') && !row.headers.has('set-cookie');
} finally { await new Promise(resolve => server.close(resolve)); }

console.log(JSON.stringify(results));
if (!Object.values(results).every(Boolean)) throw Error('Desktop transfer regression ' + JSON.stringify(results));
