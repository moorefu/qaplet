// SPDX-License-Identifier: MIT
// Manual bounded overlap. Check live ledgers after JS close and a subsequent owner turn.
import http from 'node:http';
import net from 'node:net';
import {resourceUsage} from 'qaplet:runtime';

const delay = ms => new Promise(done => setTimeout(done, ms));
const listen = server => new Promise((resolve, reject) => {
  server.on('error', reject);
  server.listen(0, '127.0.0.1', () => resolve('127.0.0.1:' + server.address().port));
});
const close = server => new Promise(resolve => server.close(resolve));
const check = (ok, label) => { if (!ok) throw Error(label); };
const total = 96;
const log = {ws:0, sse:0, bytes:0, peakBuffered:0, peakSockets:0, peakQueued:0, refused:0};
function sample() {
  const s = resourceUsage();
  log.peakSockets = Math.max(log.peakSockets, Number(s.networkSockets));
  log.peakQueued = Math.max(log.peakQueued, Number(s.socketQueuedBytes));
  check(s.networkSockets <= 64n && s.tlsSockets === 0n, 'socket census');
  return s;
}

const events = http.createServer((req, res) => {
  if (req.url === '/feed') {
    res.setHeader('Content-Type', 'text/event-stream');
    let n = 0;
    const push = () => {
      res.write('data: ' + n++ + '\n\n');
      if (n < total) setTimeout(push, 16);
      else res.end();
    };
    push();
  } else {
    for (let i = 0; i < 32; ++i) res.write('x'.repeat(16384));
    sample();
    res.end();
  }
});
const echo = WebSocket.createServer(peer => {
  peer.onmessage = e => peer.send(e.data);
});
const base = 'http://' + await listen(events);
const address = 'ws://' + await listen(echo) + '/';

async function interrupted() {
  for (let i = 0; i < 8; ++i) {
    const temp = http.createServer(() => {});
    await listen(temp);
    const port = temp.address().port;
    await close(temp);
    await new Promise((resolve, reject) => {
      const s = net.connect({port, host:'127.0.0.1', family:4});
      s.on('connect', () => reject(Error('unexpected connection')));
      s.on('error', e => {
        if (!/ECONNREFUSED|TCP connect failed/.test(String(e))) reject(e);
        else ++log.refused;
      });
      s.on('close', resolve);
    });
    await delay(12);
  }
}

async function slow() {
  const response = await fetch(base + '/bulk');
  const reader = response.body.getReader();
  for (;;) {
    const {value, done} = await reader.read();
    if (done) break;
    sample();
    check(value.every(b => b === 120), 'unexpected payload');
    log.bytes += value.length;
    await delay(9);
  }
  reader.releaseLock();
  check(log.bytes === 524288, 'partial body');
}

try {
  await Promise.all([interrupted(), slow(), new Promise((resolve, reject) => {
    const sub = new EventSource(base + '/feed', {timeout:10000});
    sub.onerror = e => reject(e.error);
    sub.onmessage = e => {
      if (e.data !== String(log.sse++)) reject(Error('SSE order'));
      if (log.sse === total) { sub.close(); resolve(); }
    };
  }), new Promise((resolve, reject) => {
    const ws = new WebSocket(address);
    const send = () => {
      ws.send(String(log.ws));
      log.peakBuffered = Math.max(log.peakBuffered, ws.bufferedAmount);
      sample();
    };
    ws.onopen = send;
    ws.onmessage = e => {
      if (e.data !== String(log.ws++)) reject(Error('WebSocket order'));
      if (log.ws === total) ws.close(1000, 'done');
      else setTimeout(send, 16);
    };
    ws.onerror = e => reject(e.error);
    ws.onclose = e => e.wasClean && e.code === 1000 && log.ws === total ?
      resolve() : reject(Error('WebSocket close'));
  })]);
} finally {
  await Promise.all([close(echo), close(events)]);
}
for (let i = 0; i < 50 && sample().networkSockets; ++i) await delay(10);
check(sample().networkSockets === 0n && sample().socketQueuedBytes === 0n, 'native leak');
check(log.refused === 8 && log.sse === total && log.peakBuffered > 0, 'incomplete');
console.log(JSON.stringify(log));
