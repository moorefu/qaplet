// SPDX-License-Identifier: MIT
import net from 'node:net';
import tls from 'node:tls';
import http from 'node:http';
import process from 'node:process';
import {createHash} from 'node:crypto';
import {readFileSync, openSync, writeSync, fsyncSync, closeSync} from 'node:fs';

const [layer, portText, sizeText, countText] = process.argv.slice(2);
const port = Number(portText), size = Number(sizeText), count = Number(countText);
const host = '127.0.0.1';
const ca = ['D4', 'D10'].includes(layer) ? readFileSync('issuer.pem', 'utf8') : undefined;
const save = ['D8', 'D9', 'D10'].includes(layer);
const hash = ['D7', 'D9', 'D10'].includes(layer);
const now = () => performance.now();

let operation;
function discard(add) {
  return new Promise((resolve, reject) => {
    function receive(stream) {
      let ended = false;
      stream.on('error', reject);
      stream.on('data', add);
      stream.on('end', () => { ended = true; resolve(); });
      stream.on('close', () => { if (!ended) reject(new Error('premature close')); });
    }
    if (layer === 'D5') {
      operation = 'http';
      http.get({host, port, agent:false, maxBodySize:size}, res => {
        receive(res);
        if (res.statusCode !== 200) reject(new Error('HTTP ' + res.statusCode));
      }).on('error', reject);
    } else {
      operation = ca ? 'tls' : 'tcp';
      const socket = ca
        ? tls.connect({host, port, ca, servername:'localhost', ALPNProtocols:['http/1.1']})
        : net.connect({host, port});
      receive(socket);
      socket.on(ca ? 'secureConnect' : 'connect', () => socket.write('!'));
    }
  });
}

async function transfer(index) {
  const start = now();
  let bytes = 0, writes = 0, chunks = 0, firstMs, sha256;
  function add(chunk) {
    if (!chunks++) firstMs = now() - start;
    bytes += chunk.length;
  }
  try {
    if (['D3', 'D4', 'D5'].includes(layer)) {
      await discard(add);
    } else {
      const digest = hash ? createHash('sha256') : undefined;
      const fd = save ? openSync('body-' + index, 'wx', 0o600) : undefined;
      try {
        const url = (ca ? 'https://localhost' : 'http://' + host) + ':' + port + '/';
        operation = 'fetch';
        const res = await fetch(url, {ca, redirect:'error', maxBodySize:size});
        if (res.status !== 200 || (ca && res.headers.get('content-encoding') !== 'gzip'))
          throw new Error('unexpected fetch response ' + res.status);
        for await (const chunk of res.body) {
          add(chunk);
          if (digest) digest.update(chunk);
          if (save) {
            for (let pos = 0; pos < chunk.length;) {
              ++writes;
              const n = writeSync(fd, chunk, pos, chunk.length - pos, null);
              if (!(n > 0)) throw new Error('short write');
              pos += n;
            }
          }
        }
        if (digest) sha256 = digest.digest('hex');
        if (save) fsyncSync(fd);
      } finally {
        if (save) closeSync(fd);
      }
    }
    if (bytes !== size) throw new Error('wrong length ' + bytes);
    return {bytes, chunks, writes, firstMs, ms:now()-start, sha256};
  } catch (err) {
    return {bytes, chunks, error:String(err), code:err?.code, cause:String(err?.cause)};
  }
}

// M4.1 timer lag, retaining the first tick after completion outside elapsed.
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
const samples = await Promise.all(Array.from({length:count}, (_, i) => transfer(i)));
const elapsed = now() - start;
done = true;
await stopped;
let usage;
if (process.argv[7] === 'usage') {
  const {resourceUsage} = await import('qaplet:runtime');
  usage = {};
  for (const [name, n] of Object.entries(resourceUsage())) usage[name] = Number(n);
}
console.log(JSON.stringify({elapsed, samples, lag, usage, operation, features:[ca !== undefined, save, hash]}));
