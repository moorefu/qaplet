// SPDX-License-Identifier: MIT
// Self-contained smoke example. No external service or installed package.
import http from 'node:http';

const server = http.createServer((req, res) => {
  if (req.url === '/events') {
    res.setHeader('content-type', 'text/event-stream');
    res.end('data: connected\n\n');
  } else {
    res.setHeader('content-type', 'application/json');
    res.end(JSON.stringify({message:'hello, Qaplet'}));
  }
});
function start(service) {
  return new Promise((resolve, reject) => {
    service.on('error', reject);
    service.listen(0, '127.0.0.1', () => resolve('127.0.0.1:' + service.address().port));
  });
}
const url = 'http://' + await start(server);
try {
  const response = await fetch(url + '/hello', {timeout:5000});
  console.log('HTTP', response.status, (await response.json()).message);
  await new Promise((resolve, reject) => {
    const events = new EventSource(url + '/events', {timeout:5000});
    events.onmessage = e => {
      console.log('SSE', e.data);
      events.close();
      resolve();
    };
    events.onerror = e => reject(e.error);
  });
} finally { await new Promise(resolve => server.close(resolve)); }

const echo = WebSocket.createServer(peer => {
  peer.onmessage = e => peer.send(e.data);
});
const address = await start(echo);
try {
  await new Promise((resolve, reject) => {
    const ws = new WebSocket('ws://' + address + '/');
    ws.onopen = () => ws.send('echo');
    ws.onmessage = e => {
      console.log('WebSocket', e.data);
      ws.close();
    };
    ws.onerror = e => reject(e.error);
    ws.onclose = e => e.code === 1000 ? resolve() : reject(new Error('Abnormal close'));
  });
} finally { await new Promise(resolve => echo.close(resolve)); }
