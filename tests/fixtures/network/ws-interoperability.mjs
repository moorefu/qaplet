// SPDX-License-Identifier: MIT
// One endpoint per process. Run with scripts/m45/ws/check.py.
import {Buffer} from 'node:buffer';
import fs from 'node:fs';
import http from 'node:http';
import process from 'node:process';
import WebSocket, {Sender, WebSocketServer} from 'ws';

const [role, scenario, port] = process.argv.slice(2);
const host = '127.0.0.1';
const path = '/interop';
const protocol = 'echo.v1';
const large = scenario === 'large-binary';
const largeSize = 70 * 1024;
const offer = scenario === 'declined-offer';
const deflate = scenario === 'negotiated-deflate';
const options = {perMessageDeflate:deflate || (offer && role === 'client'), maxPayload:large ? largeSize : 4096};
const client = role === 'client';
const remote = client ? 'server' : 'client';
const immediate = scenario === 'close';
const refused = scenario === 'reject-path';
const noProtocol = scenario === 'reject-protocol';
const target = refused ? '/wrong-path' : path;
const split = /^(partial|truncated)-to-(client|server)$/.exec(scenario);
const trace = [];
const code = immediate ? 4001 : 1000;
const reason = immediate ? 'server done' : '再见';

function check(ok, what) {
  if (!ok) throw new Error(role + ' ' + what);
}
check(client || role === 'server', 'role');
check(offer || deflate || immediate || scenario === 'exchange' || large || refused || noProtocol || split, 'scenario');

// Keep the stack even when a failed event callback stops stdout delivery.
process.on('uncaughtExceptionMonitor', error => {
  fs.writeFileSync(role + '.stack', String(error) + '\n' + error.stack);
  if (!client && refused && !http.STATUS_CODES && error.stack.includes('abortHandshake')) {
    fs.writeFileSync('unsupported', 'ws HTTP 400 requires node:http.STATUS_CODES\n');
  }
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
    trace.push(...events, 'close ' + status);
    resolve();
  });

  function start() {
    check(ws.protocol === protocol && ws.readyState === WebSocket.OPEN, 'negotiation');
    check(ws.extensions === (deflate ? 'permessage-deflate' : ''), 'unexpected extension ' + ws.extensions);
    if (offer || deflate) trace.push('extensions ' + ws.extensions);
    trace.push('open');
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

function abnormalClose(ws, resolve) {
  ws.on('message', () => check(false, 'unexpected message'));
  ws.on('close', (status, detail) => {
    check(ws.readyState === WebSocket.CLOSED && status === 1006 &&
          Buffer.isBuffer(detail) && !detail.length, 'abnormal close ' + status);
    trace.push('close ' + status);
    resolve();
  });
}

function rejectedClient(ws, resolve) {
  const expected = refused ? 'Unexpected server response: 400' : 'Server sent no subprotocol';
  ws.on('open', () => check(false, 'unexpected open'));
  ws.on('error', error => {
    check(ws.readyState === WebSocket.CLOSING && error.message === expected, String(error));
    trace.push(error.message);
  });
  ws.on('close', () => check(trace.join() === expected, 'rejection events ' + trace));
  abnormalClose(ws, resolve);
}

function splitFrame(ws, resolve, reject) {
  const truncated = split[1] === 'truncated';
  const receiving = split[2] === role;
  const masked = split[2] === 'server';
  const payload = binary(receiving ? remote : role);
  const size = (masked ? 8 : 4) + payload.length;
  // One FIN frame. Stop inside the header, extended length, optional mask
  // and payload. Never release the next bytes until a read is acknowledged.
  const stops = [0, 1, 3, ...(masked ? [6] : []), 19, size - 1];
  let index = 0;
  let delivered = false;
  ws.on('error', reject);
  ws.on('close', (status, detail) => {
    check(index === stops.length && delivered === (receiving && !truncated),
          'incomplete sequence ' + trace);
    check(ws.readyState === WebSocket.CLOSED && status === (truncated ? 1006 : code) &&
          Buffer.isBuffer(detail) && detail.toString() === (truncated ? '' : reason),
          'split close ' + status);
    trace.push('close ' + status);
    resolve();
  });

  function start() {
    check(ws.protocol === protocol && ws.readyState === WebSocket.OPEN, 'negotiation');
    trace.push('open');
    const socket = ws._socket;
    if (receiving) {
      let bytes = 0;
      function acknowledge() {
        trace.push('read ' + bytes);
        ++index;
        ws.send('read ' + bytes);
      }
      function onData(chunk) {
        bytes += chunk.length;
        check(bytes <= stops[index], 'read past stop ' + bytes);
        if (bytes === stops[index]) {
          if (bytes === size - 1) socket.removeListener('data', onData);
          acknowledge();
        }
      }
      socket.on('data', onData);
      ws.on('message', (data, isBinary) => {
        check(!truncated && !delivered && index === stops.length, 'unexpected message');
        check(isBinary && Buffer.isBuffer(data) && data.equals(payload), 'split payload');
        delivered = true;
        trace.push('binary');
        ws.close(code, reason);
      });
      acknowledge();
    } else {
      const frame = Buffer.concat(Sender.frame(payload, {fin:true, opcode:2, mask:masked}));
      check(frame.length === size, 'frame size');
      ws.on('message', (data, isBinary) => {
        const offset = stops[index++];
        check(!isBinary && offset !== undefined && data.toString() === 'read ' + offset,
              'unexpected acknowledgement ' + data);
        trace.push('ack ' + offset);
        if (truncated && offset === size - 1) socket.end();
        else socket.write(frame.subarray(offset, stops[index] ?? size));
      });
    }
  }
  if (client) ws.once('open', start);
  else start();
}

function largeBinary(ws, resolve, reject) {
  // One uncompressed FIN frame per direction, using the 64-bit length field.
  function payload(sender) {
    const data = Buffer.alloc(largeSize);
    for (let i = 0; i < data.length; ++i) data[i] = (i ^ (i >>> 8) ^ sender.charCodeAt(0)) & 255;
    return data;
  }
  let received = false;
  ws.on('error', reject);
  ws.on('message', (data, isBinary) => {
    check(!received && isBinary && Buffer.isBuffer(data) && data.equals(payload(remote)),
          'large binary bytes');
    received = true;
    trace.push('binary ' + data.length);
    if (client) ws.close(code, reason);
    else ws.send(payload(role));
  });
  ws.on('close', (status, detail) => {
    check(received && ws.readyState === WebSocket.CLOSED && status === code &&
          Buffer.isBuffer(detail) && detail.toString() === reason, 'large close ' + status);
    trace.push('close ' + status);
    resolve();
  });
  function start() {
    check(ws.protocol === protocol && ws.readyState === WebSocket.OPEN &&
          ws.extensions === '', 'negotiation');
    trace.push('open');
    if (client) ws.send(payload(role));
  }
  if (client) ws.once('open', start);
  else start();
}

const connected = large ? largeBinary : split ? splitFrame : exchange;
if (client) {
  check(/^[1-9]\d{0,4}$/.test(port) && Number(port) <= 65535, 'port');
  await new Promise((resolve, reject) => {
    const ws = new WebSocket('ws://' + host + ':' + port + target, protocol,
                             {...options, handshakeTimeout:3000});
    if (refused || noProtocol) rejectedClient(ws, resolve);
    else connected(ws, resolve, reject);
  });
} else {
  const server = http.createServer();
  let wss;
  await new Promise((resolve, reject) => {
    if (refused) server.once('upgrade', (request, socket) => {
      check(request.url === target, 'rejection target');
      trace.push('upgrade');
      socket.on('error', reject);
      socket.once('close', () => {
        trace.push('socket closed');
        resolve();
      });
    });
    if (noProtocol) options.handleProtocols = () => false;
    wss = new WebSocketServer({...options, server, path});
    wss.on('error', reject);
    wss.once('connection', (ws, request) => {
      check(!refused && request.url === path, 'target');
      if (offer || deflate) {
        check(/(?:^|,)\s*permessage-deflate\s*(?:;|,|$)/i.test(request.headers['sec-websocket-extensions'] || ''),
              'missing permessage-deflate offer');
        trace.push('received permessage-deflate offer');
      }
      if (noProtocol) {
        check(ws.protocol === '' && ws.readyState === WebSocket.OPEN, 'unexpected protocol');
        trace.push('connection');
        ws.on('error', reject);
        abnormalClose(ws, resolve);
      } else connected(ws, resolve, reject);
    });
    server.listen(0, host, () => fs.writeFileSync('port', String(server.address().port) + '\n'));
  });
  check(wss.clients.size === 0, 'retained clients');
  await new Promise((resolve, reject) => wss.close(error => error ? reject(error) : resolve()));
  await new Promise((resolve, reject) => server.close(error => error ? reject(error) : resolve()));
  trace.push('server closed');
}
fs.writeFileSync(role + '.events.json', JSON.stringify(trace) + '\n');
console.log(role + ' ' + scenario + ' passed');
