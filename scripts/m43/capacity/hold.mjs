// SPDX-License-Identifier: MIT
// Manual loopback fixture. Keep the peer-driven wake protocol from M4.2.
import net from 'node:net';
import process from 'node:process';
import {resourceUsage} from 'qaplet:runtime';

const [port, count, cap] = process.argv.slice(2).map(Number);
const active = [], closed = [];
let failure, stopping = false;
function snapshot() {
  return Object.fromEntries(Object.entries(resourceUsage()).map(([k, v]) => [k, Number(v)]));
}
function open() {
  return new Promise((resolve, reject) => {
    const socket = net.connect({host:'127.0.0.1', port, family:4});
    let connected = false;
    socket.on('error', error => {
      if (connected) failure ??= error;
      reject(error);
    });
    closed.push(new Promise(done => socket.on('close', () => {
      if (connected && !stopping) failure ??= Error('premature close');
      done();
    })));
    socket.on('connect', () => {
      connected = true;
      active.push(socket);
      resolve();
    });
  });
}

const before = snapshot();
const start = performance.now();
while (active.length < count) await open();
const connectMs = performance.now() - start;
let rejection = '';
let rejectionCause = null;
if (count === cap) {
  try {
    await open();
  } catch (error) {
    if (!(error instanceof RangeError) || error.message !== 'socket limit') throw error;
    rejection = String(error);
    // resourceUsage() exposes neither native handle nor registration headroom.
    rejectionCause = 'unproven';
  }
  if (!rejection) throw Error('extra connection succeeded');
}
const held = snapshot();
if (held.networkSockets !== count || active.length !== count) throw Error('wrong census');
if (failure) throw failure;
// socket_open appends, so the last connection is the tail of the native list.
const tail = active[count - 1];
let closeStart;
tail.on('data', bytes => {
  if (bytes.length !== 1) throw Error('unexpected echo request');
  if (bytes[0] !== 46) return tail.write(bytes);
  stopping = true;
  closeStart = performance.now();
  for (const socket of active) socket.destroy();
});
tail.write('!');
await Promise.all(closed);
if (failure) throw failure;
const closeMs = performance.now() - closeStart;
const onClose = snapshot();
const retireStart = performance.now();
while (resourceUsage().networkSockets && performance.now() - retireStart < 2000)
  await new Promise(done => setTimeout(done, 2));
const after = snapshot();
const retireMs = performance.now() - retireStart;
console.log(JSON.stringify({before, held, onClose, after, rejection, rejectionCause, connectMs, closeMs, retireMs}));
