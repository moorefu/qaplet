// SPDX-License-Identifier: MIT
// Inject the exact JS factory. Fail allocation without exhausting the host.
import {EventEmitter} from 'node:events';
import {Buffer} from 'node:buffer';
import {URL} from 'node:url';

function check(ok, detail) {
  if (!ok) throw new Error(detail);
}

class Transport extends EventEmitter {
  destroys = 0;
  write() {}
  end() {}
  destroy() { ++this.destroys; this.destroyed = true; }
}

function exercise(mode) {
  const s = new Transport();
  const net = {connect: () => s};
  const primitive = kind => Buffer.alloc(kind === true ? 16 : kind === false ? 4 : 20);
  const timers = new Set();
  const fail = Error('timer quota');
  globalThis.setTimeout = (fn, delay) => {
    if (mode === 'initial' || delay === 2000) throw fail;
    timers.add(fn);
    return fn;
  };
  globalThis.clearTimeout = id => timers.delete(id);
  const {WebSocket} = factory(primitive, net, net, Buffer, URL, EventEmitter);
  let socket, clean, closed = 0;
  try {
    socket = new WebSocket(mode === 'tls' ? 'wss://localhost/' : 'ws://localhost/');
  } catch (error) {
    check(mode === 'initial' && error === fail, 'wrong exception');
  }
  if (mode !== 'initial') {
    const errors = [];
    socket.onerror = ev => errors.push(ev.error);
    socket.onclose = ev => { clean = ev.wasClean; ++closed; };
    if (mode === 'tls' || mode === 'plain') {
      s.emit('error', Error('handshake'));
    } else {
      s.emit('connect');
      s.emit('data', Buffer.from('HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\n' +
        'Connection: Upgrade\r\nSec-WebSocket-Accept: ' + primitive('').toString('base64') + '\r\n\r\n'));
      check(socket.readyState === WebSocket.OPEN, 'upgrade failed');
      if (mode === 'peer') s.emit('data', Buffer.from([136, 0]));
      else {
        let caught;
        try { socket.close(); } catch (error) { caught = error; }
        check(caught === fail, 'timer rejection lost');
      }
    }
    if (mode === 'peer') check(errors.length === 1 && errors[0] === fail, 'lost timer error');
    if (mode === 'local') check(!errors.length, 'duplicate timer error');
    s.emit('close', false);
    socket.close();
    check(clean === false && closed === 1 && socket.readyState === 3, 'invalid terminal state');
  }
  for (const name of ['connect','secureConnect','error','end','close','data'])
    check(!s.listenerCount(name), 'retained ' + name);
  check(!timers.size && s.destroys === 1, 'timer or socket not retired');
}

const factory = /*INSERT_WS_FACTORY*/;
function fragmentedReads() {
  // Count requested backing bytes, independent of host timing and Buffer pooling.
  let allocated = 0;
  const tracked = {};
  for (const name of ['alloc','from','concat']) tracked[name] = (...args) => {
    const result = Buffer[name](...args);
    allocated += result.length;
    return result;
  };
  const s = new Transport();
  const net = {createServer: accept => accept(s)};
  const {WebSocket} = factory(() => Buffer.alloc(20), net, null, tracked, URL, EventEmitter);
  const messages = [];
  let failure;
  WebSocket.createServer(peer => {
    peer.onerror = e => { failure = e.error; };
    peer.onmessage = ({data}) => messages.push(data);
  });
  const upgrade = Buffer.from('GET / HTTP/1.1\r\nHost: localhost\r\nUpgrade: websocket\r\n' +
    'Connection: Upgrade\r\nSec-WebSocket-Version: 13\r\nSec-WebSocket-Key: ' +
    Buffer.alloc(16).toString('base64') + '\r\n\r\n');
  for (const c of upgrade) s.emit('data', Buffer.from([c]));
  const payload = Buffer.alloc(65535, 42);
  const mask = [1,2,3,4];
  const frame = Buffer.concat([Buffer.from([130,254,255,255,...mask]), payload]);
  for (let i=0; i<payload.length; ++i) frame[i+8] ^= mask[i%4];
  allocated = 0;
  // Split the extended length and mask, then coalesce the last byte with
  // a fragmented binary message, ping and a partial continuation.
  for (let i=0; i<frame.length-1;) {
    const end = Math.min(frame.length-1, i + (i < 8 ? 1 : 128));
    const part = Buffer.from(frame.subarray(i,end));
    s.emit('data', part);
    check(part.equals(frame.subarray(i,end)), 'input changed');
    part.fill(0);
    i = end;
  }
  check(!messages.length && !s.destroyed, 'premature delivery');
  s.emit('data', Buffer.from([frame[frame.length-1], 2,129,...mask,8, 137,128,...mask, 128]));
  check(messages.length === 1 && messages[0].equals(payload), 'masked frame');
  check(allocated < frame.length * 6, 'excess buffering: ' + allocated);
  messages[0].fill(0);
  s.emit('data', Buffer.from([129,...mask,11]));
  check(messages.length === 2 && messages[1].equals(Buffer.from([9,10])), 'continuation');
  s.emit('data', Buffer.from([130,254,0]));
  check(!failure, 'premature length rejection');
  s.emit('data', Buffer.from([125]));
  check(failure && s.destroyed, 'accepted non-canonical length');
  s.emit('close', true);
}

fragmentedReads();
for (const mode of ['initial','tls','plain','peer','local']) exercise(mode);
console.log('ws lifecycle ok');
