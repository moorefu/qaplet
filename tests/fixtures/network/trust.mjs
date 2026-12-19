// SPDX-License-Identifier: MIT
import {readFileSync} from 'node:fs';
import https from 'node:https';
import tls, {createCABundle} from 'node:tls';

const base = process.argv[2];
const issuer = readFileSync('issuer.pem', 'utf8').trim();
const other = readFileSync('untrusted.pem', 'utf8').trim();
const roots = [other.replace(/\r?\n/g, '\r\n'), issuer];
const ca = createCABundle(roots);
roots.pop();
if (tls.createCABundle !== createCABundle || ca !== roots[0] + '\n' + issuer + '\n')
  throw new Error('CA snapshot mismatch');

async function rejects(run, expected) {
  try { await run(); }
  catch (error) {
    if (error.message.includes(expected)) return;
    throw error;
  }
  throw new Error('Expected failure: ' + expected);
}

for (const invalid of [[], Array(1), [issuer, null], [issuer, ''], [issuer + '\0'],
                       [issuer + '\n' + other], [issuer, 'system']]) {
  await rejects(() => createCABundle(invalid), 'PEM');
}
await rejects(() => createCABundle([issuer, 'A'.repeat(1048576)]), 'too large');

const connection = {host:'127.0.0.1', port:Number(new URL(base).port), timeout:5000, ca};
function connect(servername) {
  return new Promise((resolve, reject) => {
    const socket = tls.connect({...connection, servername}, () => {
      socket.end();
      resolve();
    });
    socket.on('error', reject);
  });
}
const verify = 'TLS handshake or certificate verification failed';
await connect('localhost');
await rejects(() => connect('wrong.invalid'), verify);
await rejects(() => tls.connect({...connection, rejectUnauthorized:false}), 'TLS requires');

async function hello(options) {
  const response = await fetch(base + '/hello', {timeout:5000, ...options});
  if (response.status !== 200 || (await response.json()).message !== 'hello, Qaplet')
    throw new Error('HTTPS response mismatch');
}
await hello({ca:readFileSync('issuer.pem')});
await hello({ca:issuer + '\n'});
await hello({ca});
await rejects(() => hello({}), 'TLS requires');
await rejects(() => hello({ca, rejectUnauthorized:false}), 'TLS verification required');
const wrong = createCABundle([other]);
await rejects(() => hello({ca:wrong}), verify);
const bad = '-----BEGIN CERTIFICATE-----\nAAAA\n-----END CERTIFICATE-----';
await rejects(() => hello({ca:createCABundle([issuer, bad])}), 'TLS configuration failed');

// A pooled connection authenticated with both roots cannot satisfy the narrower policy.
const agent = new https.Agent({keepAlive:true, maxFreeSockets:1});
function pooled(ca) {
  return new Promise((resolve, reject) => {
    const req = https.get(base + '/pool', {ca, agent, timeout:5000}, res => {
      res.on('data', () => {});
      res.on('end', () => resolve(req.reusedSocket));
    });
    req.on('error', reject);
  });
}
try {
  if (await pooled(ca) || !(await pooled(ca))) throw new Error('Expected same-policy reuse');
  await rejects(() => pooled(wrong), verify);
} finally {
  agent.destroy();
}
console.log('TLS trust checks passed');
