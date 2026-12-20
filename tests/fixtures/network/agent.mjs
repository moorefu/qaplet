// SPDX-License-Identifier: MIT
import http from 'node:http';
import https from 'node:https';
import {readFileSync} from 'node:fs';
import process from 'node:process';

const [base, pem] = process.argv.slice(2);
const client = pem ? https : http;
const options = {timeout:5000};
if (pem) options.ca = readFileSync(pem, 'utf8');
const agent = new client.Agent({keepAlive:true, maxFreeSockets:1});
function read() {
  return new Promise((resolve, reject) => {
    const req = client.get(base+'/pool', {...options, agent}, res => {
      res.on('data', () => {});
      res.on('end', () => resolve([res.headers['x-client-port'], req.reusedSocket]));
    });
    req.on('error', reject);
  });
}
try {
  const [port, initial] = await read();
  const [other, reused] = await read();
  if (!port || port !== other || initial || !reused) throw new Error('Agent failed to reuse');
} finally { agent.destroy(); }
const checks = ['POST','PUT','PATCH','DELETE','HEAD'].map(async method => {
  const body = method === 'HEAD' ? undefined : method + '-test';
  const response = await fetch(base + '/echo', {...options, method, body});
  if (await response.text() !== (body ?? '')) throw new Error('Invalid ' + method);
});
await Promise.all(checks);
await new Promise((resolve, reject) => {
  let receipt = false;
  const req = client.request(base + '/echo', {...options, method:'POST'}, res => {
    let body = '';
    res.on('data', data => { body += data.toString(); });
    res.on('end', () => receipt && body === 'one-two' ? resolve() : reject(new Error('Bad chunked upload')));
  });
  req.on('error', reject);
  req.write('one-', err => {
    if (err) reject(err);
    else receipt = true;
  });
  req.end('two');
});
console.log('agent, concurrent verbs and chunked upload ok');
