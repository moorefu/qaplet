// SPDX-License-Identifier: MIT
// One process per layer and size. Only the Python fixture chooses ports.
import net from 'node:net';
import tls from 'node:tls';
import http from 'node:http';
import https from 'node:https';
import process from 'node:process';
import {createHash} from 'node:crypto';
import {readFileSync, openSync, writeSync, fsyncSync, closeSync} from 'node:fs';

const [layer, portText, sizeText, sha256, counts, warmText, repsText] = process.argv.slice(2);
const port = Number(portText), size = Number(sizeText), warm = Number(warmText);
const host = '127.0.0.1', url = 'http://' + host + ':' + port + '/';
const ca = ['tls', 'https', 'https-file', 'slow', 'reuse'].includes(layer)
  ? readFileSync('issuer.pem', 'utf8') : null;
const save = layer === 'file' || layer === 'https-file';
const now = () => performance.now();

function verifier() {
  const hash = createHash('sha256');
  let bytes = 0;
  return {
    add(chunk) { hash.update(chunk); bytes += chunk.length; },
    finish() {
      const actual = hash.digest('hex');
      if (bytes !== size || actual !== sha256)
        throw new Error('Transfer mismatch ' + bytes + ' ' + actual);
    }
  };
}

function receive(stream, resolve, reject, fd) {
  const check = verifier();
  let ended = false, pauses = 0, bytes = 0;
  function delayRead() {
    stream.pause();
    pauses++;
    setTimeout(() => stream.resume(), 5);
  }
  stream.on('error', reject);
  if (layer === 'slow') delayRead();
  stream.on('data', chunk => {
    try {
      check.add(chunk);
      if (fd !== undefined) writeAll(fd, chunk);
      bytes += chunk.length;
      if (layer === 'slow' && bytes < size) delayRead();
    } catch (error) {
      reject(error);
      stream.destroy();
    }
  });
  stream.on('end', () => {
    ended = true;
    try { check.finish(); resolve(pauses); } catch (error) { reject(error); }
  });
  stream.on('close', () => { if (!ended) reject(new Error('Premature close')); });
}

function socket() {
  return new Promise((resolve, reject) => {
    const options = {host, port, family:4};
    const stream = ca ? tls.connect({...options, ca, servername:'localhost', ALPNProtocols:['http/1.1']})
                      : net.connect(options);
    receive(stream, resolve, reject);
    stream.on(ca ? 'secureConnect' : 'connect', () => stream.write('!'));
  });
}

function request(agent = false, fd, reused = false) {
  return new Promise((resolve, reject) => {
    const client = ca ? https : http;
    const options = ca ? {ca, servername:'localhost', ALPNProtocols:['http/1.1']} : {};
    const req = client.get({host, port, agent, ...options}, res => {
      receive(res, resolve, reject, fd);
      if (res.statusCode !== 200 || (reused && !req.reusedSocket)) {
        reject(new Error(res.statusCode !== 200 ? 'HTTP ' + res.statusCode : 'Socket not reused'));
        res.destroy();
      }
    }).on('error', reject);
  });
}

async function reuse() {
  const agent = new https.Agent({keepAlive:true, maxSockets:1, maxFreeSockets:1});
  try {
    await request(agent);
    await request(agent, undefined, true);
    return {reusedSocket:true};
  } finally {
    agent.destroy();
  }
}

function writeAll(fd, chunk) {
  for (let pos = 0; pos < chunk.length;) {
    const n = writeSync(fd, chunk, pos, chunk.length - pos, null);
    if (n <= 0) throw new Error('Short write');
    pos += n;
  }
}

async function download(dest) {
  const fd = save ? openSync(dest, 'wx', 0o600) : undefined;
  try {
    if (ca) {
      const pauses = await request(false, fd);
      if (layer === 'slow') return {pauses};
    } else {
      const response = await fetch(url, {redirect:'error'});
      if (response.status !== 200) throw new Error('Fetch ' + response.status);
      const check = verifier();
      for await (const chunk of response.body) {
        check.add(chunk);
        if (fd !== undefined) writeAll(fd, chunk);
      }
      check.finish();
    }
    if (fd !== undefined) fsyncSync(fd);
  } finally {
    if (fd !== undefined) closeSync(fd);
  }
}

// One session delivers four ordered ASCII messages, each of the requested size.
function messages() {
  return new Promise((resolve, reject) => {
    const ws = layer === 'ws';
    const peer = ws ? new WebSocket('ws://' + host + ':' + port + '/') : new EventSource(url);
    let received = 0;
    peer.onerror = e => { peer.close(); reject(e.error ?? new Error(e.message || 'Stream error')); };
    peer.onmessage = e => {
      if (e.data !== String(received).repeat(size)) {
        peer.close();
        return reject(new Error('Unexpected message ' + received));
      }
      if (++received === 4) {
        if (ws) peer.close(1000, 'ok');
        else { peer.close(); resolve(); }
      }
    };
    if (ws) peer.onclose = e => {
      if (received === 4 && e.code === 1000 && e.wasClean && e.reason === 'ok') resolve();
      else reject(new Error('WS close ' + e.code + ' after ' + received));
    };
  });
}

const operation = {tcp:socket, tls:socket, http:() => request(), fetch:download,
                   https:download, 'https-file':download, slow:download, reuse,
                   file:download, sse:messages, ws:messages}[layer];

async function batch(count, iteration) {
  // Keep the first pending tick after completion so short bursts have a sample.
  const lag = [];
  let done = false;
  const stopped = new Promise(resolve => {
    function arm() {
      const due = now() + 2;
      setTimeout(() => {
        lag.push(Math.max(0, now() - due));
        if (done) resolve();
        else arm();
      }, 2);
    }
    arm();
  });
  const start = now();
  const samples = await Promise.all(Array.from({length:count}, async (_, index) => {
    const t = now();
    const file = 'body-' + count + '-' + iteration + '-' + index;
    try {
      const details = await operation(file);
      return {ms:now()-t, file:save ? file : undefined, ...details};
    } catch (e) {
      return {ms:now()-t, error:String(e), code:e?.code};
    }
  }));
  const elapsed = now() - start;
  done = true;
  await stopped;
  console.log(JSON.stringify({count, iteration, warmup:iteration < warm, elapsed, lag, samples}));
}

for (const count of counts.split(',').map(Number)) {
  for (let i = 0; i < warm + Number(repsText); i++) await batch(count, i);
}
