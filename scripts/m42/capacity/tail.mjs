// SPDX-License-Identifier: MIT
import net from 'node:net';
import process from 'node:process';
import {resourceUsage} from 'qaplet:runtime';

const [port, count, rounds] = process.argv.slice(2).map(Number);
const active = [], closed = [];
let unexpected, stopping = false, limit = '';
function open() {
  return new Promise((resolve, reject) => {
    const socket = net.connect({host:'127.0.0.1', family:4, port});
    let connected = false;
    socket.on('error', error => {
      if (connected) unexpected = error;
      reject(error);
    });
    closed.push(new Promise(done => socket.on('close', () => {
      if (!stopping && connected) unexpected ??= Error('premature close');
      done();
    })));
    socket.on('connect', () => {
      connected = true;
      active.push(socket);
      resolve();
    });
  });
}
while (active.length < count) await open();
if (count === 64) {
  try { await open(); } catch (error) { limit = String(error); }
  if (!limit.includes('socket limit')) throw Error('missing socket limit ' + limit);
}
const usage = {};
for (const [k,v] of Object.entries(resourceUsage())) usage[k] = Number(v);
const tail = active[0]; // Native list prepends each new connection.
const samples = [];
for (let i = -1; i < rounds; ++i) {
  const reply = new Promise(resolve => tail.once('data', resolve));
  const start = performance.now();
  tail.write('q');
  const bytes = await reply;
  samples.push(Math.round((performance.now()-start)*1e6));
  if (bytes.length !== 1 || bytes[0] !== 113) throw Error('bad echo');
  if (unexpected) throw unexpected;
}
stopping = true;
for (const socket of active) socket.destroy();
await Promise.all(closed);
if (unexpected) throw unexpected;
console.log(JSON.stringify({count:active.length, limit, usage, samples}));
