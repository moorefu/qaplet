// SPDX-License-Identifier: MIT
// One endpoint per process. Run with scripts/m45/ws/check.py.
import {Buffer} from 'node:buffer';
import fs from 'node:fs';
import http from 'node:http';
import process from 'node:process';
import WebSocket, {WebSocketServer} from 'ws';

const [role, scenario, port] = process.argv.slice(2);
const host = '127.0.0.1';
const path = '/interop';
const protocol = 'echo.v1';
const options = {perMessageDeflate:false, maxPayload:4096};
const client = role === 'client';
const remote = client ? 'server' : 'client';
const immediate = scenario === 'close';
const code = immediate ? 4001 : 1000;
const reason = immediate ? 'server done' : '再见';

function check(ok, what) {
  if (!ok) throw new Error(role + ' ' + what);
}
check(client || role === 'server', 'role');
check(immediate || scenario === 'exchange', 'scenario');

// Keep the stack even when a failed event callback stops stdout delivery.
process.on('uncaughtExceptionMonitor', error => {
  fs.writeFileSync(role + '.stack', String(error) + '\n' + error.stack);
});

function binary(sender) {
  // A nonzero byte offset, all byte values and a 16-bit frame length.
  const data = Buffer.alloc(259, 0x55).subarray(1, 258);
  for (let i = 0; i < data.length; ++i) data[i] = (i + sender.charCodeAt(0)) & 255;
  return data;
}
const ping = sender => Buffer.from([0, sender.charCodeAt(0), 255]);

function exchange(ws, resolve, reject) {
  const events = [];
  const writes = [];
  const sent = name => error => {
    if (error) reject(error);
    else writes.push(name);
  };
  ws.on('error', reject);
  ws.on('message', (data, isBinary) => {
    check(Buffer.isBuffer(data), 'message type');
    if (isBinary) {
      check(data.equals(binary(remote)), 'binary bytes');
      events.push('binary');
    } else {
      check(data.toString() === remote + ' 你好🌍', 'text');
      events.push('text');
    }
  });
  ws.on('ping', data => {
    check(data.equals(ping(remote)), 'ping bytes');
    events.push('ping');
  });
  ws.on('pong', data => {
    check(data.equals(ping(role)), 'pong bytes');
    events.push('pong');
    if (client) ws.close(code, reason);
  });
  ws.on('close', (status, detail) => {
    check(ws.readyState === WebSocket.CLOSED && status === code &&
          Buffer.isBuffer(detail) && detail.toString() === reason, 'close ' + status);
    check(events.join() === (immediate ? '' : 'text,binary,ping,pong'), 'events ' + events);
    check(writes.join() === (immediate ? '' : 'first,last,binary,ping'), 'writes ' + writes);
    resolve();
  });

  function start() {
    check(ws.protocol === protocol && ws.readyState === WebSocket.OPEN, 'negotiation');
    if (immediate) {
      if (!client) ws.close(code, reason);
      return;
    }
    ws.send(role + ' ', {fin:false}, sent('first'));
    ws.send('你好🌍', {fin:true}, sent('last'));
    ws.send(binary(role), sent('binary'));
    ws.ping(ping(role), sent('ping'));
  }
  if (client) ws.once('open', start);
  else start();
}

if (client) {
  check(/^[1-9]\d{0,4}$/.test(port) && Number(port) <= 65535, 'port');
  await new Promise((resolve, reject) => {
    const ws = new WebSocket('ws://' + host + ':' + port + path, protocol,
                             {...options, handshakeTimeout:3000});
    exchange(ws, resolve, reject);
  });
} else {
  const server = http.createServer();
  const wss = new WebSocketServer({...options, server, path});
  await new Promise((resolve, reject) => {
    wss.on('error', reject);
    wss.once('connection', (ws, request) => {
      check(request.url === path, 'target');
      exchange(ws, resolve, reject);
    });
    server.listen(0, host, () => fs.writeFileSync('port', String(server.address().port) + '\n'));
  });
  await new Promise(resolve => wss.close(resolve));
  await new Promise(resolve => server.close(resolve));
}
console.log(role + ' ' + scenario + ' passed');
