// SPDX-License-Identifier: MIT
import http from 'node:http';
import net from 'node:net';
import {Buffer} from 'node:buffer';
function check(ok, reason) { if (!ok) throw new Error(reason); }

let retired;
const server = http.createServer((req, res) => {
  if (req.url === '/half') { res.end('z'.repeat(60000)); return; }
  if (req.url === '/echo') {
    if (retired) retired.destroy();
    retired = req;
    req.once('data', () => {
      req.pause();
      setTimeout(() => req.resume(), 25);
    });
  }
  if (req.url === '/events') {
    res.setHeader('Content-Type','text/event-stream; charset=utf-8');
    res.write(': keepalive\rid: 42\r\ndata: first\r\ndata: ');
    const tail = Buffer.from('二\r\n\r\nevent: update\ndata: next\n\n');
    res.write(tail.subarray(0, 1));
    setTimeout(() => res.end(tail.subarray(1)), 30);
    return;
  }
  if (req.url === '/stream') {
    res.setHeader('Content-Type','text/event-stream');
    res.write('data: first\n\n');
    setTimeout(() => res.end('data: second\n\n'), 20);
    return;
  }
  res.setHeader('Content-Type','application/octet-stream');
  req.on('data', bytes => {
    if (!res.write(bytes)) {
      req.pause();
      res.once('drain', () => req.resume());
    }
  });
  req.on('end', () => res.end());
});
let peers = 0, hits = 0;
server.on('request', () => ++hits);
server.on('connection', () => ++peers);
server.on('error', e => { throw e; });
await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
const url = 'http://127.0.0.1:'+server.address().port;
const agent = new http.Agent({keepAlive:true});
async function echo(payload) {
  return new Promise((resolve,reject) => {
    const req = http.request(url+'/echo',{agent, timeout:6000,method:'POST'}, res => {
      const chunks = [];
      res.on('data', chunk => chunks.push(chunk));
      res.on('end', () => resolve(Buffer.concat(chunks).toString()));
    });
    req.on('error', reject);
    req.write('first-');
    req.end(payload);
  });
}
try {
  for (const body of ['x', 'y'.repeat(131072)]) {
    check((await echo(body)) === 'first-'+body, 'stream response mismatch');
  }
  check(peers === 1 && hits === 2, 'sequential keep-alive');
} finally { agent.destroy(); }
const response = await fetch(url+'/stream',{timeout:5000});
check(response.headers.get('content-type') === 'text/event-stream','event response type');
const events = await response.text();
check(events === 'data: first\n\ndata: second\n\n','event response');
await new Promise((resolve, reject) => {
  const source = new EventSource(url+'/events',{timeout:4000});
  const events = [];
  source.onopen = () => events.push('open');
  source.onerror = e => reject(e.error);
  source.onmessage = e => events.push(e.lastEventId, e.data);
  source.addEventListener('update', e => {
    events.push(e.data);
    source.close();
    if (source.readyState !== 2 || events.join('|') !== 'open|42|first\n二|next')
      reject(new Error('wrong SSE '+events.join('|')));
    else resolve();
  });
});
await new Promise((resolve, reject) => {
  const raw = net.connect({host:'127.0.0.1',port:server.address().port,timeout:3000});
  let bytes = '';
  raw.on('error', reject);
  raw.on('data', part => { bytes += part.toString(); });
  raw.on('end', () => {
    if (!bytes.endsWith('z'.repeat(60000)+'\r\n0\r\n\r\n')) reject(new Error('truncated response'));
    else resolve();
  });
  raw.end('GET /half HTTP/1.1\r\nHost: localhost\r\n\r\n');
});
await new Promise(resolve => server.close(resolve));
check(!server.listening && server.address() === null, 'shutdown');
let denied = false;
try { net.createServer().listen(0, '0.0.0.0'); } catch { denied = true; }
check(denied, 'listener scope');
console.log('loopback server, chunked echo, keep-alive, event stream and close passed');
