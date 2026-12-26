// SPDX-License-Identifier: MIT
import {readFileSync} from 'node:fs';
import net from 'node:net';
import http from 'node:http';
import https from 'node:https';
import {resourceUsage} from 'qaplet:runtime';

const [base, secure] = process.argv.slice(2);
const connection = {host:'127.0.0.1', port:Number(new URL(base).port), timeout:3000};
const before = resourceUsage();
const issuer = readFileSync('issuer.pem');
const check = (ok, label) => { if (!ok) throw Error(label); };
const delay = ms => new Promise(resolve => setTimeout(resolve, ms));
function view() {
  const storage = new Uint8Array(issuer.length + 12);
  storage.set(issuer, 7);
  return storage.subarray(7, 7 + issuer.length);
}
function stopped() {
  const controller = new AbortController();
  controller.signal.addEventListener('abort', e => e.stopImmediatePropagation(), {once:true});
  return controller;
}
async function rejection(promise) {
  try { await promise; } catch (error) { return error; }
  throw Error('Unexpected success');
}

async function trust() {
  const ca = view();
  const request = new Request(secure + '/to', {ca, timeout:3000});
  ca.fill(0);
  check(request.ca[0] === issuer[0], 'Request kept caller bytes');
  const pending = fetch(request);
  request.ca.fill(0);
  const response = await pending;
  check(response.redirected && await response.text() === 'ok', 'redirect trust');

  const changed = view();
  changed.fill(0);
  const denied = fetch(secure, {ca:changed, timeout:3000});
  changed.set(issuer);
  check((await rejection(denied)).message.includes('Invalid PEM'), 'late trust substitution');

  const bytes = view();
  const result = new Promise((resolve, reject) => {
    const req = https.request(secure, {ca:bytes, timeout:3000}, res => {
      res.on('data', () => {});
      res.on('end', () => resolve(res.statusCode));
    });
    req.on('error', reject);
    bytes.fill(0);
    req.end();
  });
  check(await result === 200, 'delayed HTTPS request');

  await new Promise((resolve, reject) => {
    const ca = view();
    const events = new EventSource(secure + '/events', {ca, timeout:3000});
    ca.fill(0);
    events.onerror = e => reject(e.error);
    events.onmessage = e => {
      events.close();
      if (e.data === 'ok') resolve();
      else reject(Error('wrong SSE payload'));
    };
  });
}

async function cancellation(throws) {
  const failure = Error('throwing reason getter');
  function guarded() {
    const controller = stopped();
    if (throws) Object.defineProperty(controller.signal, 'reason', {get() { throw failure; }});
    return controller;
  }
  for (const kind of ['socket', 'http']) {
    const controller = guarded();
    const {signal} = controller;
    const target = kind === 'socket' ? net.connect({...connection, signal})
      : http.get(base + '/slow', {signal, timeout:3000});
    const events = [];
    const closed = new Promise(resolve => {
      target.on('error', e => events.push(e.code));
      target.on('close', () => { events.push('close'); resolve(); });
    });
    await Promise.resolve();
    controller.abort();
    check(target.destroyed, kind + ' cancellation suppressed');
    await closed;
    check(events.join() === 'ABORT_ERR,close', kind + ' terminal events');
  }

  const controller = guarded();
  const response = await fetch(base + '/trickle', {signal:controller.signal, timeout:3000});
  const reader = response.body.getReader();
  await reader.read();
  const waiting = Array.from({length:40}, () => reader.read().then(() => true, e => e));
  controller.abort(false);
  await Promise.resolve();
  await Promise.resolve();
  reader.releaseLock(); // A suppressed abort leaves reads pending and the lock held.
  check((await Promise.all(waiting)).at(-1) === (throws ? failure : false), 'pending read reason');

  const upload = guarded();
  const upstream = await fetch(base + '/trickle', {timeout:3000});
  const pending = fetch(base, {method:'POST', body:upstream.body, signal:upload.signal, timeout:3000});
  const reason = Error('cancel upload');
  upload.abort(reason);
  const rejected = rejection(pending);
  await delay(0);
  check(!upstream.body.locked && await rejected === (throws ? failure : reason), 'upload cancellation');
}

async function admission() {
  for (const early of [true, false]) {
    const controller = new AbortController();
    if (early) controller.abort(null);
    const task = fetch(base + '/trickle', {signal:controller.signal, timeout:3000});
    if (!early) controller.abort(null);
    check(await rejection(task) === null, 'explicit null abort reason');
  }
  const failure = Error('listener admission');
  for (const kind of ['socket', 'http', 'body', 'get', 'fetch']) {
    const controller = new AbortController();
    const {signal} = controller;
    let observed = 0;
    const add = signal.addEventListener;
    signal.addEventListener = function(...args) {
      add.apply(this, args);
      if (kind !== 'get' && kind !== 'fetch') throw failure;
    };
    signal.removeEventListener = () => { throw Error('removal override'); };
    Object.defineProperty(signal, 'reason', {get() { observed++; return failure; }});
    const socket = new net.Socket();
    let error;
    try {
      if (kind === 'socket') socket.connect({...connection, signal});
      if (kind === 'http') http.request(base, {signal});
      if (kind === 'body') await fetch(base, {method:'POST', body:'x', signal});
      if (kind === 'get') http.get(base, {signal, maxHeaderSize:1});
      if (kind === 'fetch') await fetch(base, {signal, maxHeaderSize:1});
    } catch (e) { error = e; }
    if (kind === 'get' || kind === 'fetch') check(error instanceof RangeError, kind + ' header limit');
    else check(error === failure, kind + ' registration error changed');
    socket.destroy = () => { observed++; };
    controller.abort();
    check(!observed, kind + ' leaked abort listener');
  }
}

await cancellation(false);
await cancellation(true);
await admission();
await trust();
for (let i = 0; i < 300 && resourceUsage().networkSockets !== before.networkSockets; ++i)
  await delay(3);
const after = resourceUsage();
for (const key of ['networkSockets', 'tlsSockets', 'socketQueuedBytes'])
  check(after[key] === before[key], key + ' not retired');
console.log('abort and trust passed');
