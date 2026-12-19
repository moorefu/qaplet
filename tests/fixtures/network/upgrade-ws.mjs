// SPDX-License-Identifier: MIT
// Exercise the original ws client and server, including their handshake checks.
import http from 'node:http';
import WebSocket, {WebSocketServer} from 'ws';

function check(ok, reason) { if (!ok) throw new Error(reason); }
const server = http.createServer();
const wss = new WebSocketServer({server, path:'/echo', perMessageDeflate:false});
const peerClosed = new Promise((resolve, reject) => {
  wss.on('error', reject);
  wss.once('connection', (peer, req) => {
    check(req.url === '/echo' && peer.protocol === 'echo', 'server negotiation');
    peer.on('error', reject);
    peer.once('message', data => peer.send(data));
    peer.once('close', (code, reason) => resolve([code, reason.toString()]));
    // The first frame can arrive in the same read as the 101.
    peer.send('ready');
  });
});
await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
const client = new WebSocket('ws://127.0.0.1:' + server.address().port + '/echo',
                             'echo', {perMessageDeflate:false, handshakeTimeout:2000});
const events = [];
const clientClosed = new Promise((resolve, reject) => {
  client.on('error', reject);
  client.once('upgrade', res => events.push(res.statusCode));
  client.once('open', () => events.push(client.protocol));
  client.on('message', data => {
    events.push(data.toString());
    if (events.length === 3) client.send('hello');
    else client.close(1000, 'done');
  });
  client.once('close', (code, reason) => resolve([code, reason.toString()]));
});
for (const result of await Promise.all([peerClosed, clientClosed]))
  check(result.join() === '1000,done', 'close handshake ' + result);
check(events.join() === '101,echo,ready,hello', 'events ' + events);
await new Promise(resolve => wss.close(resolve));
await new Promise(resolve => server.close(resolve));
console.log('ws upgrade round trip passed');
