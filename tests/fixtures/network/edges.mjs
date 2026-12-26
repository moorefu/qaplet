// SPDX-License-Identifier: MIT
import {readFileSync} from 'node:fs';
import process from 'node:process';
const [url, pem] = process.argv.slice(2);
const options = {timeout:4000};
if (pem) options.ca = readFileSync(pem, 'utf8');
for (const p of ['/chunk','/gzip','/to']) {
  const response = await fetch(url+p, options);
  if ((await response.json()).message !== 'hello, Qaplet') throw new Error(p);
  console.log('pass', p);
}
for (const [path, overrides] of [
  ['/trickle', {timeout:300}], ['/invalid', {}], ['/slow', {timeout:60}], ['/hello', {maxBodySize:2}],
  ['/hello', {signal:AbortSignal.abort()}]
]) {
  try { await (await fetch(url+path, {...options,...overrides})).text(); }
  catch (e) {
    if (['/slow','/trickle'].includes(path) && e.code !== 'ETIMEDOUT') throw e;
    if (path !== '/trickle' && !overrides.signal) {
      // The Fetch rejection wraps transport failures before a response exists.
      // Preserve the transport diagnostic in the cross-host receipt.
      const code = path === '/slow' ? 'ETIMEDOUT' :
        path === '/invalid' ? 'ERR_HTTP_INVALID_RESPONSE' : undefined;
      const Cause = path === '/hello' ? RangeError : Error;
      if (!(e instanceof TypeError) || !(e.cause instanceof Cause) ||
          e.code !== code || e.cause.code !== code ||
          e.message !== 'fetch failed: ' + e.cause.message) throw e;
      console.log('rejected', path, e.cause.message);
    } else {
      console.log('rejected', path, e.message);
    }
    continue;
  }
  throw new Error('Unexpected success ' + path);
}
import {connect} from 'node:net';
const large = await (await fetch(url+'/gzip-large', options)).arrayBuffer();
if (large.byteLength !== 2097152 || new Uint8Array(large)[2097151] !== 97)
  throw new Error('gzip resume');
for (const kind of ['abort', 'timeout', 'pre']) {
  const upstream = await fetch(url+'/trickle', options);
  const c = new AbortController();
  if (kind === 'pre') c.abort();
  if (kind === 'abort') setTimeout(() => c.abort(), 30);
  try {
    await fetch(url+'/hello', {...options, method:'POST', body:upstream.body,
      signal:c.signal, timeout:kind === 'timeout' ? 80 : 2000});
  } catch (err) {
    if (kind === 'timeout' ? err.code !== 'ETIMEDOUT' : !c.signal.aborted) throw err;
    continue;
  }
  throw new Error('Request body not cancelled');
}
if (!pem) {
  const port = Number(new URL(url).port);
  await new Promise((resolve, reject) => {
    let timeout = false, rejected = false, connected = false;
    const s = connect({host:'127.0.0.1',port,timeout:400}, () => { connected = true; });
    s.on('timeout', () => { timeout = true; });
    s.on('error', e => { rejected = e.code === 'ETIMEDOUT'; });
    s.on('close', () => connected && rejected && timeout ? resolve() : reject(new Error('idle timeout')));
  });
  await new Promise((resolve, reject) => {
    const s = connect({host:'127.0.0.1',port,timeout:1500});
    s.on('error', reject);
    s.on('drain', () => { s.destroy(); resolve(); });
    if (s.write(new Uint8Array(65536))) reject(new Error('expected pressure'));
  });
  await new Promise((resolve, reject) => {
    const s = connect({host:'127.0.0.1',port});
    Object.defineProperty(s,'remotePort',{set(){ s.destroy(); }});
    s.on('error', reject);
    s.on('close', resolve);
  });
}
console.log('gzip, request body cancellation and transport limits passed');
import http from 'node:http';
const tiny = await fetch(url+'/tiny', options);
async function until(condition) {
  const end = performance.now() + 3000;
  while (!condition()) {
    if (performance.now() >= end) throw new Error('Body state timeout');
    await new Promise(resolve => setTimeout(resolve, 5));
  }
}
// White-box barriers distinguish pressure and transport EOF from timing luck.
await until(() => tiny.body.paused);
if (tiny.body.queue.length !== 4096) throw new Error('fragment watermark');
if ((await tiny.text()) !== 'y'.repeat(9000)) throw new Error('tiny chunks');
const abort = new AbortController();
const buffered = await fetch(url+'/hello', {...options,signal:abort.signal});
await until(() => buffered.body.done && buffered.body.buffered > 0);
abort.abort();
let failed = false;
try { await buffered.text(); } catch { failed = true; }
if (!failed) throw new Error('buffered abort');
if (!pem) await new Promise((resolve, reject) => {
  let sent = 0, completed = 0, stalls = 0;
  const req = http.request(url+'/echo', {method:'POST',timeout:8000}, res => {
    let n = 0;
    res.on('data', b => { n += b.length; });
    res.on('end', () => {
      if (n !== 4100 || completed !== n || !stalls) reject(new Error('receipt count'));
      else resolve();
    });
  });
  function send() {
    while (sent < 4100) {
      const index = sent++;
      if (!req.write('x', err => {
        if (err || completed++ !== index) reject(new Error('receipt order'));
      })) {
        ++stalls;
        req.once('drain', send);
        return;
      }
    }
    req.end();
  }
  req.on('error', reject);
  send();
});
console.log('small queue pressure, ordered callbacks and buffered abort passed');
const terminal = new AbortController();
const reader = (await fetch(url+'/hello',{...options,signal:terminal.signal})).body.getReader();
while (!(await reader.read()).done) {}
terminal.abort();
if (!(await reader.read()).done) throw new Error('lost EOF');
reader.releaseLock();
if (!pem) await new Promise((resolve, reject) => {
  const s = connect({host:'127.0.0.1', port:Number(new URL(url).port), timeout:2000});
  s.on('error', reject);
  let callbacks = 0;
  function fill() {
    while (s.write('', () => {
      if (++callbacks === 1) fill();
    })) {}
  }
  fill();
  s.once('drain', () => {
    s.destroy();
    if (callbacks !== 4096) reject(new Error('stale drain'));
    else resolve();
  });
});
const falsy = new AbortController();
const retained = await fetch(url+'/hello', {...options,signal:falsy.signal});
await until(() => retained.body.done && retained.body.buffered > 0);
const cancelledReader = retained.body.getReader();
falsy.abort(false);
for (let i = 0; i < 2; i++) {
  try { await cancelledReader.read(); }
  catch (err) { if (err === false) continue; throw err; }
  throw new Error('aborted stream changed to EOF');
}
cancelledReader.releaseLock();
const liveAbort = new AbortController();
const active = await fetch(url+'/trickle', {...options,signal:liveAbort.signal});
await until(() => active.body.buffered && !active.body.done);
const activeReader = active.body.getReader();
liveAbort.abort(false);
for (let i = 0; i < 2; i++) {
  if (i) await until(() => active.body.done);
  try { await activeReader.read(); }
  catch (err) { if (err === false) continue; throw err; }
  throw new Error('abort reason changed during cleanup');
}
activeReader.releaseLock();
const signalOwner = new AbortController();
const inFlight = await fetch(url+'/trickle', {...options,signal:signalOwner.signal});
const inFlightReader = inFlight.body.getReader();
await inFlightReader.read();
const waiting = Array.from({length:40}, () => inFlightReader.read().then(() => 'read', err => err));
signalOwner.abort(false);
if ((await Promise.all(waiting)).at(-1) !== false) throw new Error('lost pending abort reason');
inFlightReader.releaseLock();
const nullAbort = new AbortController();
const waitingBody = await fetch(url+'/trickle', {...options, signal:nullAbort.signal});
const pendingReader = waitingBody.body.getReader();
await pendingReader.read();
const reads = Array.from({length:40}, () => pendingReader.read().then(() => 'read', e => e));
nullAbort.abort(null);
reads.push(pendingReader.read().then(() => 'read', e => e));
const results = await Promise.all(reads);
if (results.at(-1) !== null || results.at(-2) !== null) throw new Error('null abort reason lost');
pendingReader.releaseLock();
if (!pem) console.log('pressure boundary 64KiB passed');
