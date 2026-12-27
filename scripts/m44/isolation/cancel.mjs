// SPDX-License-Identifier: MIT
import http from 'node:http';
import {resourceUsage} from 'qaplet:runtime';

const check = (ok, message) => { if (!ok) throw Error(message); };
function snapshot() {
  const usage = resourceUsage();
  check(typeof usage.networkSockets === 'bigint' && typeof usage.socketQueuedBytes === 'bigint',
        'expected BigInt network counters');
  return usage;
}

const before = snapshot();
let held, reader, other, queued, notify, failure, closing;
let failed = false;
function stop() {
  return closing ??= new Promise(resolve => server.close(resolve));
}
const arrived = new Promise(resolve => { notify = resolve; });
const peers = new Set();
function retire() {
  for (const socket of peers) socket.destroy();
}
async function bounded(work) {
  let timer;
  try {
    return await Promise.race([work, new Promise((_, reject) => {
      timer = setTimeout(() => {
        reject(Error('cancellation settlement deadline'));
        retire();
      }, 2000);
    })]);
  } finally { clearTimeout(timer); }
}
const reads = [];
const server = http.createServer((req, res) => {
  if (req.url === '/held') {
    held = res;
    res.write('A');
    queued = snapshot().socketQueuedBytes;
  } else if (req.url === '/live') notify(res);
  else res.end('unexpected');
});
server.on('connection', peer => {
  if (closing) return peer.destroy();
  peers.add(peer);
  peer.once('close', () => peers.delete(peer));
});
await new Promise((resolve, reject) => {
  server.on('error', reject);
  server.listen(0, '127.0.0.1', resolve);
});
try {
  const listening = snapshot();
  const base = 'http://127.0.0.1:' + server.address().port;
  // A cancelled body must retire an unfinished default response without a late write.
  check(server.httpAllowHalfOpen === false, 'unexpected half-open default');
  reader = (await fetch(base + '/held', {timeout:4000})).body.getReader();
  check((await reader.read()).value?.[0] === 65, 'missing default response byte');
  const closed = new Promise(resolve => held.once('close', resolve));
  await bounded(reader.cancel());
  await bounded(closed);
  check(held.closed && !held.socket.writable && !held.writableFinished, 'default response not retired');
  reader.releaseLock();

  // Only a half-open server retains the write side after observing the peer FIN.
  server.httpAllowHalfOpen = true;
  reader = (await fetch(base + '/held', {timeout:4000})).body.getReader();
  const first = await reader.read();
  check(!first.done && first.value.length === 1, 'first byte');
  check(queued > before.socketQueuedBytes, 'unaccounted write');
  const settled = new Set();
  const pending = Array.from({length:4}, () => reader.read());
  pending.forEach((read, i) => reads.push(read.finally(() => settled.add(i))));
  check(new Set(pending).size === 4, 'duplicate reader promise');
  await Promise.resolve();
  check(settled.size === 0, 'early read settlement');
  let locked = false;
  try { reader.releaseLock(); } catch (error) { locked = error instanceof TypeError; }
  check(locked, 'reads were not pending');
  check(snapshot().networkSockets > listening.networkSockets, 'held socket not counted');
  other = fetch(base + '/live', {timeout:4000}).then(response => response.text());
  // A second request must have reached the server before cancelling the first.
  const live = await bounded(Promise.race([arrived, other]));
  check(peers.size === 2 && live.socket !== held.socket, 'expected two live requests');
  check(settled.size === 0, 'read settled before cancel');
  const eof = new Promise(resolve => {
    held.socket.once('end', resolve);
    held.socket.once('close', resolve);
  });
  await bounded(reader.cancel());
  // Do not release the response until the peer actually observes cancellation.
  await bounded(eof);
  check(held.socket.writable && !held.closed, 'half-open response not writable');
  held.end('late');
  check(held.writableEnded, 'late response not submitted');
  for (const item of await bounded(Promise.all(reads)))
    check(item.done && item.value === undefined, 'pending read survived cancel');
  reader.releaseLock();
  reader = undefined;
  live.end('B');
  check(await bounded(other) === 'B' && first.value[0] === 65, 'peer or retained byte');
} catch (error) {
  // A half-open server waits for unfinished responses even after cancellation.
  failed = true;
  failure = error;
  stop();
  try {
    retire();
    await bounded(Promise.allSettled([reader?.cancel(), ...reads, other]));
  } catch (cleanup) { console.error('socket cleanup', cleanup); }
}
try {
  await bounded(stop());
} catch (close) {
  if (!failed) throw close;
  console.error('server close', close);
}
if (failed) throw failure;
for (let i = 0; i < 300; ++i) {
  await new Promise(resolve => setTimeout(resolve, 3));
  const now = snapshot();
  if (now.networkSockets === before.networkSockets && now.socketQueuedBytes === before.socketQueuedBytes)
    break;
  check(i < 299, 'unretired sockets or queued bytes');
}
console.log('pending cancellation ok');
