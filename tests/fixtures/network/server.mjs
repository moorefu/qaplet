// SPDX-License-Identifier: MIT
import http from 'node:http';
import EventEmitter from 'node:events';
import process from 'node:process';
import net from 'node:net';
import {Buffer} from 'node:buffer';
function check(ok, reason) { if (!ok) throw new Error(reason); }

// A synchronous write exception cannot tell us if the peer got any bytes.
// Neither the same socket nor its partially committed head can be reused.
for (const accepted of [false, true]) for (const property of ['ordinary', 'readonly', 'throwing']) {
  let writes = 0, destroyed = 0, bytes, error;
  const failure = new Error('transport write');
  const socket = {
    write(chunk) { ++writes; if (accepted) bytes = chunk; throw failure; },
    destroy() { ++destroyed; }
  };
  const res = new http.ServerResponse({method:'GET', headers:{}, socket});
  if (property === 'readonly') Object.defineProperty(res, 'writableEnded', {value:false, writable:false});
  if (property === 'throwing') Object.defineProperty(res, 'writableEnded', {
    get() { return false; },
    set() { throw new Error('public state'); }
  });
  try { res.writeHead(201, 'First'); } catch (e) { error = e; }
  check(error === failure && res.headersSent && !res.writable && destroyed === 1 &&
    res.writableEnded === (property === 'ordinary') &&
    !!bytes === accepted, 'ambiguous write terminates response');
  for (const again of [() => res.writeHead(200), () => res.write('x'), () => res.end()]) {
    let rejected = false;
    try { again(); } catch { rejected = true; }
    check(rejected && writes === 1 && destroyed === 1, 'no retry after write failure');
  }
}

let retired;
const server = http.createServer((req, res) => {
  if (req.url === '/implicit') {
    const failure = new Error('status setter');
    Object.defineProperty(res, 'statusMessage', {set() { throw failure; }, configurable:true});
    let error;
    try { res.writeHead(201, 'First', {x:'stale'}); } catch (e) { error = e; }
    check(error === failure && !res.headersSent && !res.hasHeader('x') &&
      res.statusCode === 200, 'implicit status after rejected message');
    delete res.statusMessage;
    return res.end('ok');
  }
  if (req.url === '/head-owner') {
    Object.defineProperty(res, 'statusCode', {value:200, writable:false, configurable:true});
    let error;
    try { res.writeHead(201); } catch (e) { error = e; }
    check(error instanceof TypeError && !res.headersSent, 'read-only status');
    Object.defineProperty(res, 'statusCode', {writable:true});
    const failure = new Error('status setter');
    Object.defineProperty(res, 'statusMessage', {set() { throw failure; }, configurable:true});
    try { res.writeHead(201, 'First', {x:'stale'}); } catch (e) { error = e; }
    check(error === failure && !res.headersSent && !res.hasHeader('x'), 'throwing status');
    let nested;
    Object.defineProperty(res, 'statusMessage', {set() {
      try { res.writeHead(202, 'Nested'); } catch (e) { nested = e.code; }
    }});
    res.writeHead(200, 'Final', {'Content-Length':2});
    check(nested === 'ERR_HTTP_HEADERS_SENT' && res.headersSent, 'nested head rejected');
    return res.end('ok');
  }
  if (req.url === '/redirect') {
    res.setHeader('Location', '/old');
    for (const args of [[600], [302, 'bad\r\nreason'], [302, {location:'/bad', 'transfer-encoding':'chunked'}],
                        [302, {'Content-Length':'-1'}], [302, {x:'x'.repeat(16384)}]]) {
      let rejected = false;
      try { res.writeHead(...args); } catch { rejected = true; }
      check(rejected && !res.headersSent && res.getHeader('Location') === '/old', 'rejected head');
    }
    check(res.writeHead(302, {location:'/new?q=1'}) === res && res.headersSent, 'writeHead');
    let locked;
    try { res.writeHead(200); } catch (e) { locked = e.code; }
    check(locked === 'ERR_HTTP_HEADERS_SENT', 'second head');
    return res.end('redirect');
  }
  if (req.url === '/new?q=1') return res.writeHead(200, 'Custom', {'Content-Length':4}).end('done');
  if (req.url === '/half') { res.end('z'.repeat(60000)); return; }
  if (req.url === '/echo') {
    if (retired) retired.destroy();
    retired = req;
    req.once('data', () => {
      req.pause();
      setTimeout(() => req.resume(), 25);
    });
  }
  if (req.url === '/events') {
    res.setHeader('Content-Type','text/event-stream; charset=utf-8');
    res.write(': keepalive\rid: 42\r\ndata: first\r\ndata: ');
    const tail = Buffer.from('二\r\n\r\nevent: update\ndata: next\n\n');
    res.write(tail.subarray(0, 1));
    setTimeout(() => res.end(tail.subarray(1)), 30);
    return;
  }
  if (req.url === '/stream') {
    res.setHeader('Content-Type','text/event-stream');
    res.write('data: first\n\n');
    setTimeout(() => res.end('data: second\n\n'), 20);
    return;
  }
  res.setHeader('Content-Type','application/octet-stream');
  req.on('data', bytes => {
    if (!res.write(bytes)) {
      req.pause();
      res.once('drain', () => req.resume());
    }
  });
  req.on('end', () => res.end());
});
let peers = 0, hits = 0;
server.on('request', () => ++hits);
server.on('connection', () => ++peers);
server.on('error', e => { throw e; });
await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
const url = 'http://127.0.0.1:'+server.address().port;
const agent = new http.Agent({keepAlive:true});
async function echo(payload) {
  return new Promise((resolve,reject) => {
    const req = http.request(url+'/echo',{agent, timeout:6000,method:'POST'}, res => {
      const chunks = [];
      res.on('data', chunk => chunks.push(chunk));
      res.on('end', () => resolve(Buffer.concat(chunks).toString()));
    });
    req.on('error', reject);
    req.write('first-');
    req.end(payload);
  });
}
try {
  for (const body of ['x', 'y'.repeat(131072)]) {
    check((await echo(body)) === 'first-'+body, 'stream response mismatch');
  }
  check(peers === 1 && hits === 2, 'sequential keep-alive');
} finally { agent.destroy(); }
for (const [path, status, reason, body] of [
  ['/implicit', 200, 'OK', 'ok'],
  ['/redirect', 302, 'Found', 'redirect'], ['/new?q=1', 200, 'Custom', 'done']
]) {
  await new Promise((resolve, reject) => {
    http.get(url + path, response => {
      check(response.statusCode === status && response.statusMessage === reason, 'status line');
      if (status === 302) check(response.headers.location === '/new?q=1', 'merged headers');
      let data = '';
      response.on('data', bytes => { data += bytes.toString(); });
      response.on('end', () => { check(data === body, 'framed response'); resolve(); });
    }).on('error', reject);
  });
}
const response = await fetch(url+'/stream',{timeout:5000});
check(response.headers.get('content-type') === 'text/event-stream','event response type');
const events = await response.text();
check(events === 'data: first\n\ndata: second\n\n','event response');
await new Promise((resolve, reject) => {
  const source = new EventSource(url+'/events',{timeout:4000});
  const events = [];
  source.onopen = () => events.push('open');
  source.onerror = e => reject(e.error);
  source.onmessage = e => events.push(e.lastEventId, e.data);
  source.addEventListener('update', e => {
    events.push(e.data);
    source.close();
    if (source.readyState !== 2 || events.join('|') !== 'open|42|first\n二|next')
      reject(new Error('wrong SSE '+events.join('|')));
    else resolve();
  });
});
await new Promise((resolve, reject) => {
  const raw = net.connect({host:'127.0.0.1',port:server.address().port,timeout:3000});
  let bytes = '';
  raw.on('error', reject);
  raw.on('data', part => { bytes += part.toString(); });
  raw.on('end', () => {
    if (!bytes.endsWith('z'.repeat(60000)+'\r\n0\r\n\r\n')) reject(new Error('truncated response'));
    else resolve();
  });
  raw.end('GET /half HTTP/1.1\r\nHost: localhost\r\n\r\n');
});
await new Promise((resolve, reject) => {
  const raw = net.connect({host:'127.0.0.1',port:server.address().port,timeout:3000});
  let text = '';
  raw.on('error', reject);
  raw.on('data', part => { text += part.toString(); });
  raw.on('end', () => {
    if (text.startsWith('HTTP/1.1 200 Final\r\n') && text.indexOf('HTTP/1.1', 1) === -1 &&
        text.endsWith('\r\n\r\nok')) resolve();
    else reject(new Error('unexpected committed heads ' + text));
  });
  raw.end('GET /head-owner HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n');
});
await new Promise(resolve => server.close(resolve));
check(!server.listening && server.address() === null, 'shutdown');
let denied = false;
try { net.createServer().listen(0, '0.0.0.0'); } catch { denied = true; }
check(denied, 'listener scope');
// Abort a reused socket and interrupt a streaming Fetch response. Only
// servers explicitly accepting half-open requests should retain a peer.
async function cancellation() {
  let controller, reused, requests = 0, closed = 0, finished = 0, blocked = false;
  const local = http.createServer((req, res) => {
    requests++;
    if (req.url === '/delay') return setTimeout(() => res.end('later'), 1100);
    if (req.url === '/ok') return res.end('ready');
    res.on('close', () => closed++);
    res.on('finish', () => finished++);
    if (req.url === '/never') controller.abort();
    else {
      for (let i = 0; i < 8 && !blocked; ++i)
        blocked = !res.write(Buffer.alloc(32768));
    }
  });
  await new Promise((resolve, reject) => {
    local.once('error', reject);
    local.listen(0, '127.0.0.1', resolve);
  });
  const port = local.address().port;
  const base = 'http://127.0.0.1:' + port;
  const agent = new http.Agent({keepAlive:true});
  const options = {agent, timeout:4000};
  const events = [];
  let deadline;
  function healthy() {
    return new Promise((resolve, reject) => {
      const request = http.get(base + '/ok', options, response => {
        response.on('error', reject);
        response.on('data', () => {});
        response.on('end', () => resolve(request.reusedSocket));
      });
      request.on('error', reject);
    });
  }
  try {
    check(local.httpAllowHalfOpen === false, 'unexpected half-open default');
    check(!await healthy(), 'initial connection');
    controller = new AbortController();
    await new Promise((resolve, reject) => {
      const request = http.get(base + '/never', {...options, signal:controller.signal},
        () => reject(Error('unexpected response')));
      request.on('error', e => events.push(e.code));
      request.on('close', () => {
        events.push('close');
        reused = request.reusedSocket;
        resolve();
      });
    });
    controller.abort();
    check(reused && !await healthy() && await healthy(), 'cancelled socket was pooled');
    const body = new AbortController();
    const reader = (await fetch(base + '/partial', {signal:body.signal, timeout:4000})).body.getReader();
    check(!(await reader.read()).done, 'missing partial reply');
    check(blocked, 'response never applied backpressure');
    await new Promise(resolve => setTimeout(resolve, 30));
    const reason = new Error('stop response');
    body.abort(reason);
    check(await reader.read().then(() => false, e => e === reason), 'queued reader abort');
    reader.releaseLock();
    const slow = await fetch(base + '/delay', {timeout:4000});
    check(await slow.text() === 'later', 'ordinary delayed response lost');
    check(closed === 2, 'cancelled peers held open');
    local.httpAllowHalfOpen = true;
    await new Promise((resolve, reject) => {
      const raw = net.connect({host:'127.0.0.1', port, timeout:3000});
      let text = '';
      raw.on('error', reject);
      raw.on('data', chunk => { text += chunk.toString(); });
      raw.on('end', () => text.endsWith('later\r\n0\r\n\r\n') ? resolve() : reject(Error('late reply lost')));
      raw.end('GET /delay HTTP/1.1\r\nHost: localhost\r\n\r\n');
    });
  } finally {
    agent.destroy();
    try {
      await new Promise((resolve, reject) => {
        deadline = setTimeout(() => reject(Error('server retained cancelled peers')), 4000);
        local.close(resolve);
      });
    } finally { clearTimeout(deadline); }
  }
  check(requests === 7 && closed === 2 && !finished, 'unfinished response lifecycle');
  check(events.join() === 'ABORT_ERR,close', 'duplicate cancel events');
}
await cancellation();

// Retaining closed transports for application diagnostics must not also
// retain the HTTP parser and shutdown guards in the shared listener quota.
async function closedSockets() {
  const held = [];
  const closed = [];
  const user = () => {};
  function save(socket) {
    held.push(socket);
    socket.on('error', user);
    closed.push(new Promise(resolve => socket.once('close', resolve)));
  }
  const local = http.createServer((req, res) => res.end('ok'));
  local.on('connection', save);
  await new Promise(resolve => local.listen(0, '127.0.0.1', resolve));
  try {
    await new Promise((resolve, reject) => {
      const request = http.get('http://127.0.0.1:' + local.address().port, response => {
        response.on('data', user);
        response.on('end', resolve);
      });
      request.on('socket', save);
      request.on('error', reject);
    });
  } finally {
    await new Promise(resolve => local.close(resolve));
  }
  await Promise.all(closed);
  check(held.length === 2, 'client and server sockets');
  for (const socket of held) {
    check(socket.destroyed && socket.eventNames().length === 1 &&
          socket.listenerCount('error') === 1 && socket.listeners('error')[0] === user,
          'retired socket lost user data or retained HTTP listeners');
  }
}
await closedSockets();

// The close snapshot must reach the application even if a teardown hook
// throws. An idle pool must still retire the other entries and report the error.
async function throwingRemoval(pooled) {
  const marker = Error('removeListener');
  const sockets = [], closed = [];
  const agent = pooled ? new http.Agent({keepAlive:true}) : undefined;
  const local = http.createServer((req, res) => res.end('ok'));
  await new Promise(resolve => local.listen(0, '127.0.0.1', resolve));
  let armed = !pooled, hits = 0, reported, deadline;
  const failure = new Promise(resolve => reported = resolve);
  function save(socket) {
    sockets.push(socket);
    closed.push(new Promise(resolve => socket.on('close', resolve)));
    socket.on('removeListener', name => {
      if (armed && name === 'data') { hits++; throw marker; }
    });
  }
  function send() {
    return new Promise((resolve, reject) => {
      const request = http.get('http://127.0.0.1:' + local.address().port, {agent}, response => {
        response.on('data', () => {});
        response.on('end', resolve);
      });
      request.on('socket', save);
      request.on('error', reject);
    });
  }
  if (!pooled) process.on('unhandledRejection', reported);
  try {
    await Promise.all(pooled ? [send(), send()] : [send()]);
    if (pooled) {
      armed = true;
      try { agent.destroy(); } catch (err) { reported(err); }
    }
    const timeout = new Promise((_, reject) => {
      deadline = setTimeout(() => reject(Error('teardown lost close or hook exception')), 3000);
    });
    const [reason] = await Promise.race([Promise.all([failure, ...closed]), timeout]);
    check(reason === marker && hits === sockets.length && hits === (pooled ? 2 : 1), 'hook exception');
    for (const socket of sockets) {
      check(socket.destroyed && socket.eventNames().length === 2 &&
            socket.listenerCount('close') === 1 && socket.listenerCount('removeListener') === 1,
            'internal listener survived teardown exception');
    }
  } finally {
    armed = false;
    clearTimeout(deadline);
    if (!pooled) process.off('unhandledRejection', reported);
    for (const socket of sockets) socket.destroy();
    await new Promise(resolve => local.close(resolve));
  }
}
await throwingRemoval(false);
await throwingRemoval(true);

// newListener runs before the registration is visible. A synchronous end
// there must not leave an idle handler or occupy the sole pool slot.
async function retiredDuringAdmission(event, destroy = false) {
  const agent = new http.Agent({keepAlive:true, maxFreeSockets:1});
  const local = http.createServer((req, res) => res.end('ok'));
  await new Promise(resolve => local.listen(0, '127.0.0.1', resolve));
  const url = 'http://127.0.0.1:' + local.address().port;
  const user = () => {};
  let held, notify, deadline, ended = 0;
  const closed = new Promise(resolve => notify = resolve);
  function send() {
    return new Promise((resolve, reject) => {
      const request = http.get(url, {agent}, response => {
        response.on('data', user);
        response.on('end', () => resolve(request.reusedSocket));
      });
      request.on('socket', socket => {
        if (held) return;
        held = socket;
        socket.on('error', user);
        socket.once('close', notify);
        socket.on('newListener', function adding(name) {
          if (name !== event) return;
          socket.off('newListener', adding);
          ended++;
          if (destroy) agent.destroy();
          else socket.emit('end');
        });
      });
      request.on('error', reject);
    });
  }
  try {
    check(!await send(), 'first request reused');
    if (destroy) check(held.destroyed, 'agent destroy missed a pending lease');
    await Promise.race([closed, new Promise((_, reject) => {
      deadline = setTimeout(() => reject(Error('retired lease stayed open')), 3000);
    })]);
    check(ended === 1 && held.destroyed && held.eventNames().length === 1 &&
          held.listenerCount('error') === 1 && held.listeners('error')[0] === user,
          'idle listener installed after retirement');
    check(!await send() && await send(), 'retired lease occupied idle slot');
  } finally {
    clearTimeout(deadline);
    agent.destroy();
    await new Promise(resolve => local.close(resolve));
  }
}
await retiredDuringAdmission('data');
await retiredDuringAdmission('error');
await retiredDuringAdmission('data', true);

// A synchronous upgrade during a partially installed registration gives
// the application ownership of the socket before on('drain') returns.
async function upgradeDuringAttach() {
  const local = http.createServer();
  let held, upgraded = 0;
  local.prependListener('connection', socket => {
    held = socket;
    socket.on('newListener', function inject(name) {
      if (name !== 'drain') return;
      socket.off('newListener', inject);
      socket.emit('data', Buffer.from('GET / HTTP/1.1\r\nHost: localhost\r\nConnection: Upgrade\r\nUpgrade: echo\r\n\r\n'));
    });
  });
  const done = new Promise(resolve => local.on('upgrade', (_, socket) => {
    ++upgraded;
    socket.once('close', resolve);
    socket.destroy();
  }));
  await new Promise(resolve => local.listen(0, '127.0.0.1', resolve));
  const client = net.connect({host:'127.0.0.1', port:local.address().port, timeout:3000});
  try {
    await done;
    check(upgraded === 1 && held.destroyed && !held.eventNames().length, 'HTTP subscription after Upgrade');
  } finally {
    client.destroy();
    await new Promise(resolve => local.close(resolve));
  }
}

// An Upgrade can run inside newListener, before HTTP reserves its slot.
// Keep the socket open after handoff and inspect it after registration unwinds.
async function retainedUpgrade(mode) {
  const local = http.createServer();
  let held, shared;
  const upgrade = socket => socket.emit('data', Buffer.from('GET / HTTP/1.1\r\nHost: localhost\r\nConnection: Upgrade\r\nUpgrade: echo\r\n\r\n'));
  if (mode === 'end') local.on('connection', upgrade);
  local.prependListener('connection', socket => {
    held = socket;
    if (mode === 'end') return socket.on('removeListener', name => {
      if (name === 'data') socket.emit('end');
    });
    socket.on('newListener', function inject(name, fn) {
      if (name !== 'drain') return;
      socket.off('newListener', inject);
      if (mode === 'shared') { shared = fn; socket.on(name, fn); }
      upgrade(socket);
    });
  });
  const done = new Promise(resolve => local.on('upgrade', (_, socket) => {
    if (mode === 'quota') {
      socket.setMaxListeners(0);
      for (let i = 0; i < 256; ++i) socket.on('held', () => {});
    }
    if (mode === 'hook') socket.on('removeListener', name => {
      if (name === 'drain') throw new Error('late HTTP teardown');
    });
    resolve();
  }));
  await new Promise(resolve => local.listen(0, '127.0.0.1', resolve));
  const client = net.connect({host:'127.0.0.1', port:local.address().port, timeout:3000});
  try {
    await done;
    check(held && !held.destroyed, 'HTTP closed an upgraded socket');
    const drains = held.rawListeners('drain');
    check(shared ? drains.length === 1 && drains[0] === shared : !drains.length,
          'HTTP altered a drain registration it never owned');
  } finally {
    held?.destroy();
    client.destroy();
    await new Promise(resolve => local.close(resolve));
  }
}

async function cancelWithThrowingFinishHook() {
  const local = http.createServer((req, res) => res.end());
  await new Promise(resolve => local.listen(0, '127.0.0.1', resolve));
  let held, ended = 0, closed = 0, calls = 0;
  const marker = new Error('finish removal');
  try {
    await new Promise((resolve, reject) => {
      const req = http.request('http://127.0.0.1:' + local.address().port);
      req.on('removeListener', name => { if (name === 'finish') throw marker; });
      req.on('close', () => { ++closed; });
      req.on('socket', socket => {
        held = socket;
        try { req.destroy(); reject(new Error('swallowed removal error')); }
        catch (err) { if (err !== marker) reject(err); }
        resolve();
      });
      req.end(err => { ++calls; if (err) ++ended; });
    });
    check(held?.destroyed && ended === 1 && calls === 1 && closed === 1, 'Incomplete request cancellation');
  } finally {
    held?.destroy();
    await new Promise(resolve => local.close(resolve));
  }
}

// Re-registering an observed function creates a new application-owned slot.
async function registeredAgain(replace) {
  const local = http.createServer();
  let held, drain;
  const marker = () => {};
  local.prependListener('connection', socket => {
    held = socket;
    socket.on('newListener', function inject(name) {
      if (name !== 'error') return;
      socket.off('newListener', inject);
      [drain] = socket.rawListeners('drain');
      if (replace) socket.off('drain', drain);
      socket.on('drain', marker);
      socket.on('drain', drain);
      socket.emit('data', Buffer.from('GET / HTTP/1.1\r\nHost: localhost\r\nConnection: Upgrade\r\nUpgrade: echo\r\n\r\n'));
    });
  });
  const done = new Promise(resolve => local.on('upgrade', resolve));
  await new Promise(resolve => local.listen(0, '127.0.0.1', resolve));
  const client = net.connect({host:'127.0.0.1', port:local.address().port, timeout:3000});
  try {
    await done;
    const left = held.rawListeners('drain');
    check(left.length === 2 && left[0] === marker && left[1] === drain,
          'HTTP removed or reordered the application subscription');
  } finally {
    held?.destroy();
    client.destroy();
    await new Promise(resolve => local.close(resolve));
  }
}

async function retainedFinish(mode) {
  const req = http.request('http://127.0.0.1:1/');
  let calls = 0;
  function callback(err) { ++calls; check(err, 'cancel did not fail the request'); }
  req.end(callback);
  if (mode === 'once') req.once('finish', callback);
  else if (mode === 'copy') req.on('finish', req.rawListeners('finish')[0]);
  else req.on('finish', Object.assign(() => {}, {listener:callback}));
  const user = req.rawListeners('finish')[1];
  const closed = new Promise(resolve => req.on('close', resolve));
  req.destroy();
  await closed;
  const left = req.rawListeners('finish');
  check(calls === 1 && left.length === 1 && left[0] === user, 'Removed the application finish wrapper');
}

async function finishNotification(multiple) {
  const local = http.createServer((req, res) => res.end('ok'));
  await new Promise(resolve => local.listen(0, '127.0.0.1', resolve));
  try {
    let seen, expected, calls = 0;
    const callback = () => { ++calls; };
    await new Promise((resolve, reject) => {
      const req = http.request('http://127.0.0.1:' + local.address().port, res => res.on('data', () => {}));
      req.on('error', reject);
      req.on('close', resolve);
      req.on('removeListener', (name, fn) => { if (name === 'finish') seen = fn; });
      if (multiple) req.on('finish', () => {});
      req.end(callback);
      expected = multiple ? req.rawListeners('finish')[1] : callback;
    });
    check(expected && seen === expected && calls === 1, 'Unexpected finish removal identity');
  } finally {
    await new Promise(resolve => local.close(resolve));
  }
}

async function cancelDuringRemoval() {
  const seen = [];
  const req = http.request('http://127.0.0.1:1/');
  req.on('removeListener', name => {
    if (name === 'finish') req.destroy();
  });
  req.end(err => seen.push(err?.code || 'ok'));
  const wrapper = req.rawListeners('finish')[0];
  wrapper();
  await Promise.resolve();
  wrapper();
  if (seen.join() !== 'ERR_STREAM_DESTROYED' || req.listenerCount('finish'))
    throw new Error('Cancellation during retirement: ' + seen.join());
}

// A fixed-length request can be acknowledged before end(cb). Resuming the
// last paused response bytes from newListener must not strand that callback.
async function resumeDuringEnd(status, action) {
  const local = http.createServer((req, res) => {
    req.on('data', () => {});
    req.on('end', () => { res.writeHead(status, status === 204 ? {} : {'Content-Length':'0'}); res.end(); });
  });
  await new Promise(resolve => local.listen(0, '127.0.0.1', resolve));
  let req;
  try {
    const events = [];
    let calls = 0, result, slotsAtClose, error, thrown;
    const marker = new Error('finish observer');
    const received = new Promise((resolve, reject) => {
      req = http.request('http://127.0.0.1:' + local.address().port, {
        method:'POST', headers:{'Content-Length':'1'}
      }, res => resolve(res.pause()));
      req.on('error', reject);
    });
    const ack = new Promise((resolve, reject) => {
      req.write('a', err => err ? reject(err) : resolve());
    });
    const closed = new Promise(resolve => req.on('close', () => {
      slotsAtClose = req.listenerCount('finish');
      events.push('close');
      resolve();
    }));
    const [response] = await Promise.all([received, ack]);
    req.on('error', err => { error = err; });
    let pending = 0;
    if (action === 'endThrow') response.on('end', () => { throw marker; });
    req.once('finish', () => {
      events.push('finish');
      if (action === 'slow') expire();
      if (action === 'replay') req.on('finish', req.rawListeners('finish')[0]);
      if (action === 'observer' || action === 'replay') throw marker;
    });
    req.on('newListener', name => {
      if (name !== 'finish') return;
      response.resume();
      if (action === 'repeatFin') response.pause().resume();
      if (action === 'cancel') req.destroy();
      if (action === 'timeout') expire();
    });
    function expire() {
      req.setTimeout(10);
      const until = performance.now() + 25;
      while (performance.now() < until) { /* expire in the synchronous hook */ }
    }
    function finish() {
      try { req.end(err => { ++calls; result = err; }); }
      catch (err) { thrown = err; req.destroy(); }
    }
    if (action === 'fin' || action === 'finBlocked' || action === 'repeatFin') {
      req.socket.cork();
      pending = action === 'fin' ? 1 : action === 'repeatFin' ? 2049 : 2048;
      for (let i = 0; i < pending; ++i) req.write('', err => { if (!err) --pending; });
      finish();
      await new Promise(resolve => setTimeout(resolve, 100));
      if (!req.socket.destroyed) req.socket.uncork();
    } else if (action === 'blocked') {
      req.socket.cork();
      for (let i = 0; i < 2048; ++i) req.write('', i === 2047 ? finish : () => {});
      req.socket.uncork();
    } else finish();
    await closed;
    await Promise.resolve();
    const beforeFinish = action === 'cancel' || action === 'timeout';
    if (action === 'timeout' || action === 'slow')
      check(error?.code === 'ETIMEDOUT' && response.aborted, 'Missing expiry notification');
    if (action === 'replay') req.emit('finish');
    const interrupted = action === 'observer' || action === 'replay';
    if (interrupted) check(error === marker && result === marker, 'Lost observer error');
    check(!pending && thrown === (action === 'endThrow' ? marker : undefined), 'Response delivery');
    check(calls === 1 && !!result === (beforeFinish || interrupted),
          'Unsettled request callback');
    check(events.join() === (beforeFinish ? 'close' : 'finish,close'), 'Finish/close order');
    const remaining = beforeFinish || action === 'replay' ? 1 : 0;
    check(req.listenerCount('finish') === remaining && slotsAtClose === remaining,
          'Finish subscription survived retirement');
  } finally {
    req?.destroy();
    await new Promise(resolve => local.close(resolve));
  }
}

async function endDuringAdmission(mode) {
  const req = http.request('http://127.0.0.1:1/');
  const closed = new Promise(resolve => req.on('close', resolve));
  let inner = 0, outer = 0, code, thrown;
  const marker = new Error('admission');
  req.on('newListener', function inject(event) {
    if (event !== 'finish') return;
    req.off('newListener', inject);
    if (mode === 'throw') throw marker;
    if (mode === 'destroy') return req.destroy();
    try { req.end(() => { ++inner; }); }
    catch (err) { code = err.code; }
  });
  try { req.end(err => { ++outer; check(err, 'expected cancellation'); }); }
  catch (err) { thrown = err; }
  const rolledBack = req.destroyed;
  req.destroy();
  await closed;
  const remaining = req.listenerCount('finish');
  req.emit('finish');
  if (mode === 'nested') check(code === 'ERR_STREAM_WRITE_AFTER_END', 'Accepted a second end');
  if (mode === 'throw') check(rolledBack && thrown === marker, 'Failed admission retained the request');
  else check(!thrown, 'Unexpected admission failure');
  check(!remaining && !inner && outer === (mode === 'throw' ? 0 : 1), 'Inconsistent finish ownership');
}

function reentrantRemoveAll() {
  const events = new EventEmitter();
  const a = () => {}, b = () => {}, c = () => {};
  events.on('x', a).on('x', b).on('x', c);
  events.on('removeListener', (name, fn) => { if (fn === c) events.off('x', b); });
  let code;
  try { events.removeAllListeners('x'); } catch (err) { code = err.code; }
  check(code === 'ERR_INVALID_ARG_TYPE', 'Unexpected reentrant removal error');
}

// Cancel the next request while the idle socket is being checked out,
// either just before ownership transfer or just after it.
async function cancelDuringCheckout(hook) {
  const agent = new http.Agent({keepAlive:true, maxFreeSockets:1});
  const local = http.createServer((req, res) => res.end('ok'));
  await new Promise(resolve => local.listen(0, '127.0.0.1', resolve));
  const url = 'http://127.0.0.1:' + local.address().port;
  let held, cancelled = 0, published = 0;
  try {
    await new Promise((resolve, reject) => {
      const first = http.get(url, {agent}, response => {
        response.on('data', () => {});
        response.on('end', resolve);
      });
      first.on('socket', socket => held = socket);
      first.on('error', reject);
    });
    await new Promise((resolve, reject) => {
      const second = http.get(url, {agent});
      second.on('socket', () => ++published);
      second.on('close', resolve);
      second.on('error', reject);
      held.on(hook, function cancel(name) {
        if (name !== 'data') return;
        held.off(hook, cancel);
        ++cancelled;
        second.destroy();
      });
    });
    check(cancelled === 1 && !published && held.destroyed, 'cancelled request published a socket');
  } finally {
    held?.destroy();
    agent.destroy();
    await new Promise(resolve => local.close(resolve));
  }
  check(!held.eventNames().length, 'HTTP subscription after checkout cancellation');
}

async function foreignListeners() {
  const local = http.createServer((req, res) => res.end('ok'));
  await new Promise(resolve => local.listen(0, '127.0.0.1', resolve));
  const user = () => {};
  Object.defineProperty(user, 'listener', {get() { throw Error('foreign listener accessor'); }});
  let held, alias;
  try {
    await new Promise((resolve, reject) => {
      const req = http.get('http://127.0.0.1:' + local.address().port, res => res.on('data', () => {}));
      req.on('error', reject);
      req.on('socket', socket => {
        held = socket;
        socket.once('timeout', socket.listeners('timeout')[0]);
        alias = socket.rawListeners('timeout')[1];
        socket.on('data', user);
        socket.once('close', resolve);
      });
    });
    const timeouts = held.rawListeners('timeout'), data = held.rawListeners('data');
    check(timeouts.length === 1 && timeouts[0] === alias && data.length === 1 && data[0] === user,
          'HTTP removed a foreign listener');
  } finally {
    held?.destroy();
    await new Promise(resolve => local.close(resolve));
  }
}
await upgradeDuringAttach();
for (const mode of ['hook', 'quota', 'shared', 'end']) await retainedUpgrade(mode);
await cancelWithThrowingFinishHook();
await cancelDuringRemoval();
for (const multiple of [false, true]) await finishNotification(multiple);
for (const status of [200, 204]) {
  for (const action of ['complete', 'cancel', 'timeout', 'observer', 'blocked',
                        'fin', 'finBlocked', 'repeatFin', 'slow', 'replay', 'endThrow'])
    await resumeDuringEnd(status, action);
}
for (const mode of ['throw', 'destroy', 'nested']) await endDuringAdmission(mode);
reentrantRemoveAll();
for (const replace of [false, true]) await registeredAgain(replace);
for (const mode of ['once', 'custom', 'copy']) await retainedFinish(mode);
await cancelDuringCheckout('removeListener');
await cancelDuringCheckout('newListener');
await foreignListeners();



// Leave room for only the connect callback. The next registration must
// fail without retaining the pending callback on a reachable closed socket.
async function failedAdmission() {
  const held = [];
  const noop = () => {};
  const request = http.request('http://127.0.0.1:1/');
  const failed = new Promise(resolve => request.on('error', resolve));
  request.end();
  try {
    for (let i = 0; i < 17; ++i) {
      const emitter = new EventEmitter();
      emitter.setMaxListeners(0);
      held.push(emitter);
      try {
        for (let j = 0; j < 256; ++j) emitter.on('event', noop);
      } catch (err) {
        if (err.code !== 'ERR_QAPLET_LIMIT') throw err;
        break;
      }
    }
    held[0].off('event', noop);
    check((await failed).code === 'ERR_QAPLET_LIMIT', 'listener admission');
    await Promise.resolve();
    check(request.socket?.destroyed && !request.socket.eventNames().length, 'retained connect callback');
  } finally {
    for (const emitter of held) emitter.removeAllListeners();
    request.destroy();
  }
}
await failedAdmission();


console.log('loopback server, chunked echo, keep-alive, event stream and close passed');
