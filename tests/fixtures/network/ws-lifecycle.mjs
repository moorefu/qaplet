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
for (const mode of ['initial','tls','plain','peer','local']) exercise(mode);
console.log('ws lifecycle ok');
