// SPDX-License-Identifier: MIT
import net from 'node:net';
import process from 'node:process';
import {resourceUsage} from 'qaplet:runtime';

const [port, count] = process.argv.slice(2).map(Number);
const peers = [];
const closed = [];
for (let i = 0; i < count; ++i) {
  await new Promise((resolve, reject) => {
    const socket = net.connect({host:'127.0.0.1', port, family:4});
    peers.push(socket);
    closed.push(new Promise(done => socket.on('close', done)));
    socket.on('error', reject);
    socket.on('connect', resolve);
  });
}
const end = peers[count - 1];
const sample = () => Number(resourceUsage().networkSockets);
const networkSockets = sample();
end.on('data', bytes => {
  if (bytes[0] !== 46) end.write(bytes);
  else for (const peer of peers) peer.destroy();
});
end.write('!');
await Promise.all(closed);
const onClose = sample();
const start = performance.now();
// JS close settles first. Native retirements are owner work in later slices.
while (sample() > 0 && performance.now() - start < 500)
  await new Promise(done => setTimeout(done, 2));
console.log(JSON.stringify({networkSockets, onClose, after:sample(), retireMs:performance.now()-start}));
