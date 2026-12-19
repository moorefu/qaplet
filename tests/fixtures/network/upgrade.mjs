// SPDX-License-Identifier: MIT
// Run unchanged with Node and the Network CLI. Only use IPv4 loopback.
import http from 'node:http';
import net from 'node:net';
import {Buffer} from 'node:buffer';

function check(ok, reason) { if (!ok) throw new Error(reason); }
const host = '127.0.0.1';
const headers = {Connection:'keep-alive, UpGrAde', Upgrade:'example/1'};
const switching = 'HTTP/1.1 101 Switching Protocols\r\nConnection: Upgrade\r\nUpgrade: example/1\r\n\r\n';
const binary = Buffer.from([0, 255, 13, 10, 13, 10, 128]);
const delay = ms => new Promise(resolve => setTimeout(resolve, ms));
const listen = server => new Promise(resolve => server.listen(0, host, () => resolve(server.address().port)));
const close = server => new Promise(resolve => server.close(resolve));
const unexpected = () => { throw new Error('unexpected HTTP event'); };

function checkOwner(msg, socket, head) {
  check(msg.socket === socket && msg.complete && msg.upgrade, 'message ownership');
  check(msg.headers.upgrade === 'example/1' && Buffer.isBuffer(head), 'upgrade metadata');
  for (const name of ['data', 'drain', 'error', 'timeout'])
    check(!socket.listenerCount(name), 'stale socket listener ' + name);
}

// First decline normally, then switch a leased connection to the new protocol.
async function pooled() {
  const agent = new http.Agent({keepAlive:true});
  const abort = new AbortController();
  let requests = 0, peers = 0, received = 0, sent = 0, peer, client, shutdown;
  const server = http.createServer((req, res) => {
    ++requests;
    check(!req.upgrade, 'no handler must fall back to request');
    res.statusCode = 403;
    res.end('declined');
  });
  server.on('connection', () => ++peers);
  const port = await listen(server);
  await new Promise((resolve, reject) => {
    const req = http.get({host, port, agent, headers}, res => {
      check(res.statusCode === 403, 'ordinary response');
      res.resume();
    });
    req.on('error', reject);
    req.on('close', resolve);
  });
  server.once('upgrade', (req, socket, head) => {
    checkOwner(req, socket, head);
    check(!head.length && req.url === '/switch?q=1' && req.method === 'GET', 'request line');
    check(req.headers.connection === headers.Connection, 'Connection overwritten');
    peer = socket;
    peer.pause();
    peer.on('data', chunk => {
      received += chunk.length;
      check(chunk.every(b => b === 42), 'raw data corruption');
    });
    peer.on('end', () => peer.end());
    peer.write('HTTP/1.1 103 Early Hints\r\n\r\n' + switching.slice(0, -1));
    setTimeout(() => peer.write(Buffer.concat([Buffer.from('\n'), binary])), 10);
  });
  const order = [];
  await new Promise((resolve, reject) => {
    const req = http.get({host, port, path:'/switch?q=1', headers, agent,
                          signal:abort.signal, timeout:300});
    req.on('socket', socket => socket.once('agentRemove', () => order.push('remove')));
    req.on('information', info => order.push(info.statusCode));
    req.on('response', unexpected);
    req.on('timeout', unexpected);
    req.on('error', reject);
    req.on('upgrade', (res, socket, head) => {
      order.push('upgrade');
      checkOwner(res, socket, head);
      check(req.reusedSocket && req.socket === socket && req.res === res, 'lease identity');
      check(res.statusCode === 101 && head.equals(binary), 'client binary head');
      client = socket;
      client.on('data', unexpected);
      client.on('error', err => { throw err; });
      shutdown = close(server);
    });
    req.on('close', () => {
      order.push('close');
      check(req.destroyed, 'HTTP request still active');
      resolve();
    });
  });
  check(order.join() === '103,remove,upgrade,close', 'event order ' + order);
  check(peers === 1 && requests === 1, 'unexpected HTTP reuse or dispatch');
  agent.destroy();
  abort.abort();
  await delay(400);
  check(!client.destroyed && !peer.destroyed, 'old owner closed upgraded socket');
  const block = Buffer.alloc(65536, 42);
  while (true) {
    sent += block.length;
    if (!client.write(block)) break;
    check(sent < 16 * 1024 * 1024, 'no backpressure');
  }
  const drained = new Promise(resolve => client.once('drain', resolve));
  peer.resume();
  await drained;
  const closed = new Promise(resolve => client.once('close', resolve));
  client.end();
  await Promise.all([shutdown, closed]);
  check(sent === received && order.length === 4, 'pressure or duplicate close');
}

// Split the final CRLF across writes. The head belongs only to the upgrade
// callback, and the next read belongs only to the raw socket.
async function serverHead(replay = false) {
  const server = http.createServer(unexpected);
  let retained;
  const raw = [];
  server.on('upgrade', (req, socket, head) => {
    checkOwner(req, socket, head);
    check(head.equals(binary), 'server binary head');
    retained = head;
    socket.on('end', () => socket.end());
    function attach() {
      socket.on('data', data => raw.push(data));
      socket.write(switching);
    }
    if (replay) {
      socket.unshift(head);
      // Miss the initial replay turn. Only allow the client to send more
      // bytes once the new owner has installed its listener.
      setTimeout(attach, 10);
    } else attach();
  });
  const port = await listen(server);
  await new Promise((resolve, reject) => {
    const client = net.connect({host, port}, () => {
      client.write('GET / HTTP/1.1\r\nHost: localhost\r\nConnection: Upgrade\r\nUpgrade: example/1\r\n\r');
      setTimeout(() => client.write(Buffer.concat([Buffer.from('\n'), binary])), 10);
    });
    client.on('error', reject);
    client.once('data', () => client.end('after'));
    client.on('close', resolve);
  });
  await close(server);
  const tail = Buffer.from('after');
  const expected = replay ? Buffer.concat([binary, tail]) : tail;
  check(retained.equals(binary) && Buffer.concat(raw).equals(expected),
        replay ? 'delayed head replay order' : 'head retained or replayed');
}

// Only send the tail once HTTP has handed off, so even an empty head is
// deterministic. Queue the tail and FIN before installing the raw reader.
async function delayedReader({clientSide, head, finishWriting, endFirst, discard}) {
  const request = 'GET / HTTP/1.1\r\nHost: localhost\r\nConnection: Upgrade\r\nUpgrade: example/1\r\n\r\n';
  const packet = Buffer.concat([Buffer.from(clientSide ? switching : request), head]);
  const tail = Buffer.from('after');
  const raw = [];
  let peer;
  const server = clientSide ? net.createServer(socket => {
    peer = socket;
    socket.once('data', () => socket.write(packet));
  }) : http.createServer(unexpected);
  const port = await listen(server);
  await new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error('stalled delayed reader')), 3000);
    function upgraded(msg, socket, received) {
      checkOwner(msg, socket, received);
      check(received.length <= head.length && received.equals(head.subarray(0, received.length)),
            'unexpected upgrade head prefix');
      if (endFirst) socket.end();
      if (received.length) socket.unshift(received);
      if (endFirst) socket.unshift(Buffer.from('prefix'));
      socket.on('error', reject);
      let ended = false, resumed = false;
      socket.once('end', () => {
        ended = true;
        if (discard) check(resumed, 'EOF before delayed resume');
        const prefix = Buffer.from(endFirst ? 'prefix' : '');
        check(discard ? !raw.length : Buffer.concat(raw).equals(Buffer.concat([prefix, head, tail])),
              'data before EOF on ' + (clientSide ? 'client' : 'server') + ' head=' + head.length);
        socket.end();
      });
      socket.once('close', () => {
        clearTimeout(timer);
        check(ended, 'close without EOF');
        resolve();
      });
      if (finishWriting) socket.end();
      peer.end(tail);
      setTimeout(() => {
        if (discard) {
          resumed = true;
          socket.resume();
        } else socket.on('data', chunk => raw.push(chunk));
      }, 30);
    }
    if (clientSide) {
      const req = http.get({host, port, headers, agent:false}, unexpected);
      req.on('error', reject);
      req.once('upgrade', upgraded);
    } else {
      server.once('upgrade', upgraded);
      peer = net.connect({host, port}, () => peer.write(packet));
      peer.on('error', reject);
    }
  });
  await close(server);
}

// A's receipt is the only path to uncork B. Qaplet also has a hard native
// queue limit, so exercise a rejected first uncork and a subsequent write.
async function corkedWrites(retry = false) {
  const received = [], receipts = [];
  const server = net.createServer(socket => {
    socket.on('data', chunk => received.push(chunk));
  });
  const port = await listen(server);
  const first = Buffer.alloc(retry ? 1048576 : 1, 65);
  await new Promise((resolve, reject) => {
    const client = net.connect({host, port}, () => {
      client.write(first, err => {
        if (err) return reject(err);
        receipts.push('A');
        check(client.writableLength === (retry ? 2 : 1), 'corked byte count');
        client.uncork();
      });
      client.cork();
      const last = name => err => {
        if (err) return reject(err);
        receipts.push(name);
        if (name === (retry ? 'C' : 'B')) client.end();
      };
      client.write('B', last('B'));
      if (retry) {
        let error;
        try { client.uncork(); } catch (err) { error = err; }
        check(error instanceof RangeError && error.message === 'socket queue limit',
              'expected failed uncork');
        client.write('C', last('C'));
      }
    });
    const timer = setTimeout(() => reject(new Error('stalled write receipts ' + receipts)), 3000);
    client.on('error', reject);
    client.on('close', () => { clearTimeout(timer); resolve(); });
  });
  await close(server);
  const tail = retry ? 'BC' : 'B';
  check(receipts.join('') === 'A' + tail, 'write receipt order ' + receipts);
  check(Buffer.concat(received).equals(Buffer.concat([first, Buffer.from(tail)])), 'corked wire order');
}

// No write callbacks can rescue this batch. Only drain may retry uncork.
async function drainRetry() {
  const first = Buffer.alloc(1048576, 65);
  const received = [];
  const server = net.createServer(socket => socket.on('data', chunk => received.push(chunk)));
  const port = await listen(server);
  await new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error('stalled uncork retry')), 3000);
    const client = net.connect({host, port}, () => {
      check(!client.write(first), 'expected backpressure');
      client.cork();
      client.write('B');
      let error;
      try { client.uncork(); } catch (err) { error = err; }
      check(error instanceof RangeError && error.message === 'socket queue limit',
            'expected failed callback-free uncork');
      client.write('C');
      client.once('drain', () => {
        check(client.writableLength === 2, 'lost retained batch');
        client.uncork();
        client.end('D');
      });
    });
    client.on('error', reject);
    client.once('close', () => { clearTimeout(timer); resolve(); });
  });
  await close(server);
  check(Buffer.concat(received).equals(Buffer.concat([first, Buffer.from('BCD')])), 'drain retry order');
}

async function splitCork() {
  const chunk = Buffer.alloc(40 * 1024, 0x5a);
  const received = [];
  const server = net.createServer(socket => socket.on('data', value => received.push(value)));
  const port = await listen(server);
  await new Promise((resolve, reject) => {
    const socket = net.connect({host, port}, () => {
      socket.cork();
      check(socket.write(chunk), 'early pressure');
      check(!socket.write(chunk), 'missed combined pressure');
      socket.once('drain', () => socket.end());
      socket.uncork();
    });
    socket.on('error', reject);
    socket.once('close', resolve);
  });
  await close(server);
  check(Buffer.concat(received).equals(Buffer.concat([chunk, chunk])), 'split cork bytes');
}

async function largeCork() {
  const payload = Buffer.alloc(70 * 1024, 42);
  const expected = Buffer.concat([Buffer.from('A'), payload, Buffer.from('C')]);
  const received = [], receipts = [];
  const server = net.createServer(socket => socket.on('data', chunk => received.push(chunk)));
  const port = await listen(server);
  await new Promise((resolve, reject) => {
    const client = net.connect({host, port}, () => {
      const receipt = name => err => err ? reject(err) : receipts.push(name);
      client.cork();
      client.write('A', receipt('A'));
      const ok = client.write(payload, receipt('B'));
      if (process.versions.qaplet) check(!ok, 'large write ignored backpressure');
      if (process.versions.qaplet) payload.fill(0);
      client.write('C', receipt('C'));
      client.uncork();
      client.end();
    });
    client.on('error', reject);
    client.once('close', resolve);
  });
  await close(server);
  check(receipts.join('') === 'ABC', 'large write receipt order');
  check(Buffer.concat(received).equals(expected), 'large corked wire order');
}

async function cancelled(mode) {
  const abort = new AbortController();
  const server = net.createServer(socket => {
    socket.once('data', () => {
      if (mode === 'abort') abort.abort();
      if (mode === 'unhandled') socket.write(switching);
      if (mode === 'framing')
        socket.end(switching.slice(0, -2) + 'Content-Length: 1\r\nContent-Length: 0\r\n\r\n');
    });
    socket.on('error', () => socket.destroy());
  });
  const port = await listen(server);
  const events = [];
  await new Promise(resolve => {
    const req = http.get({host, port, headers, signal:abort.signal, timeout:100});
    if (mode !== 'unhandled') req.on('upgrade', unexpected);
    req.on('response', unexpected);
    req.on('timeout', () => {
      events.push('timeout');
      req.destroy(Object.assign(new Error('deadline'), {code:'ETIMEDOUT'}));
    });
    req.on('error', err => events.push(err.code));
    req.on('close', () => { events.push('close'); resolve(); });
  });
  await close(server);
  if (mode === 'timeout') {
    check(events.join() === 'timeout,ETIMEDOUT,close', 'timeout ' + events);
  } else if (mode === 'framing') {
    check(['HPE_UNEXPECTED_CONTENT_LENGTH,close', 'ERR_HTTP_INVALID_RESPONSE,close'].includes(events.join()),
          'invalid framing ' + events);
  } else check(events.join() === (mode === 'abort' ? 'ABORT_ERR,close' : 'close'), 'cancel ' + events);
}

await pooled();
await serverHead();
await serverHead(true);
for (const clientSide of [false, true])
  for (const head of [Buffer.alloc(0), binary]) {
    await delayedReader({clientSide, head});
    await delayedReader({clientSide, head, finishWriting:true});
    await delayedReader({clientSide, head, endFirst:true});
    await delayedReader({clientSide, head, finishWriting:true, discard:true});
  }
await corkedWrites();
if (process.versions.qaplet) {
  await corkedWrites(true);
  await drainRetry();
  await splitCork();
}
await largeCork();
for (const mode of ['abort', 'timeout', 'unhandled', 'framing']) await cancelled(mode);
console.log('HTTP upgrade ownership passed');
