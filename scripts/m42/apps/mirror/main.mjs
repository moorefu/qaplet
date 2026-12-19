// SPDX-License-Identifier: MIT
// Mirror a pair of files into an empty directory, then publish a local catalog.
import http from 'node:http';
import https from 'node:https';
import process from 'node:process';
import {createHash} from 'node:crypto';
import {readFileSync, openSync, writeSync, closeSync, unlinkSync} from 'node:fs';

const host = '127.0.0.1';
const [port, ...pins] = process.argv.slice(2);
const ca = readFileSync('issuer.pem', 'utf8');
const files = ['alpha.bin', 'beta.bin'];

function check(ok, why) {
  if (!ok) throw new Error(why);
}

async function mirror(name, pin, discarded = 0) {
  const hash = createHash('sha256');
  let bytes = 0, chunks = 0, verified = false;
  const fd = openSync(name, 'wx', 0o600);
  try {
    await new Promise((resolve, reject) => {
      const options = {host, port:Number(port), path:'/' + name, ca, servername:'localhost',
                       agent:false, timeout:5000};
      const req = https.get(options, res => {
        if (res.statusCode !== 200) return reject(new Error('HTTP ' + res.statusCode));
        res.on('error', reject);
        res.on('data', chunk => {
          try {
            hash.update(chunk);
            for (let off = 0; off < chunk.length;) {
              const n = writeSync(fd, chunk, off, chunk.length - off, null);
              check(n > 0, 'short write');
              off += n;
            }
            bytes += chunk.length;
            ++chunks;
          } catch (err) {
            reject(err);
            res.destroy();
          }
        });
        res.on('end', resolve);
      });
      req.on('error', reject);
    });
    const sha256 = hash.digest('hex');
    check(chunks > 1 && sha256 === pin, 'invalid stream ' + name);
    verified = true;
    return {name, bytes, sha256, discarded};
  } catch (err) {
    // Retry once, only after a partial transfer with a premature EOF.
    if (discarded || !bytes || !/premature|unexpected EOF/i.test(err.message)) throw err;
  } finally {
    closeSync(fd);
    if (!verified) unlinkSync(name);
  }
  return mirror(name, pin, bytes);
}

function get(url, agent, reuse) {
  return new Promise((resolve, reject) => {
    const req = http.get(url, {agent, timeout:5000}, res => {
      let body = '';
      res.on('error', reject);
      res.on('data', part => { body += part.toString(); });
      res.on('end', () => {
        if (res.statusCode !== 200 || Boolean(req.reusedSocket) !== reuse)
          reject(new Error('bad response or socket reuse for ' + url));
        else resolve(body);
      });
    });
    req.on('error', reject);
  });
}

function listen(server) {
  return new Promise((resolve, reject) => {
    server.on('error', reject);
    server.listen(0, host, resolve);
  });
}

function receive(peer, ws) {
  return new Promise((resolve, reject) => {
    const messages = [];
    peer.onerror = e => { peer.close(); reject(e.error ?? new Error('event failure')); };
    peer.onmessage = e => {
      messages.push(e.data);
      if (e.data === 'ready') {
        if (ws) peer.close(1000, 'ok');
        else { peer.close(); resolve(messages); }
      }
    };
    if (ws) peer.onclose = e => {
      if (e.wasClean && e.code === 1000 && e.reason === 'ok') resolve(messages);
      else reject(new Error('unclean WebSocket close'));
    };
  });
}

async function catalog(entries) {
  const updates = [...entries.map(item => item.name), 'ready'];
  const waiting = [];
  let connections = 0;
  const server = http.createServer((req, res) => {
    if (req.url === '/events') {
      res.setHeader('Content-Type', 'text/event-stream');
      for (const item of updates) res.write('data: ' + item + '\n\n');
      res.end();
    } else if (req.url === '/watch') {
      // The first client cannot finish until all three requests are in flight.
      waiting.push(res);
      if (waiting.length === 3) for (const r of waiting) r.end('ready');
    } else if (req.url === '/') {
      res.end(files.join(','));
    } else {
      const entry = entries.find(item => req.url === '/' + item.name);
      if (!entry) res.statusCode = 404;
      res.end(entry?.sha256 ?? 'missing');
    }
  });
  server.on('connection', () => ++connections);
  await listen(server);
  const base = 'http://' + host + ':' + server.address().port;
  const agent = new http.Agent({keepAlive:true, maxFreeSockets:1});
  try {
    const reads = [];
    try {
      reads.push(await get(base + '/', agent, false));
      for (const name of files) reads.push(await get(base + '/' + name, agent, true));
    } finally {
      agent.destroy();
    }
    const catalogConnections = connections;
    check(catalogConnections === 1, 'catalog connection changed');
    const watchers = await Promise.all([1, 2, 3].map(() => get(base + '/watch', false, false)));
    const watcherConnections = connections - catalogConnections;
    check(watcherConnections === 3, 'expected three independent watchers');
    const sse = await receive(new EventSource(base + '/events', {timeout:5000}), false);
    return {reads, catalogConnections, watchers, watcherConnections, sse};
  } finally {
    await new Promise(resolve => server.close(resolve));
  }
}

async function broadcast(messages) {
  const server = WebSocket.createServer(peer => {
    for (const message of messages) peer.send(message);
  });
  await listen(server);
  try {
    return await receive(new WebSocket('ws://' + host + ':' + server.address().port + '/'), true);
  } finally {
    await new Promise(resolve => server.close(resolve));
  }
}

const entries = await Promise.all(files.map((name, i) => mirror(name, pins[i])));
const report = await catalog(entries);
const ws = await broadcast(report.sse);
console.log(JSON.stringify({entries, ...report, ws}));
