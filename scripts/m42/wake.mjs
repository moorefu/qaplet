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
console.log(JSON.stringify({networkSockets, after:sample()}));
