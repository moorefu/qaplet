// SPDX-License-Identifier: MIT
import {resourceUsage} from 'qaplet:runtime';
import net from 'node:net';
import tls from 'node:tls';
import {readFileSync} from 'node:fs';
import process from 'node:process';

const [port, mode, steps, repeats] = process.argv.slice(2);
const secure = mode === 'tls';
const options = {host:'127.0.0.1', port:Number(port), family:4};
if (secure) Object.assign(options, {servername:'localhost', ca:readFileSync('issuer.pem','utf8'),
                                    ALPNProtocols:['http/1.1']});
const sleep = ms => new Promise(done => setTimeout(done,ms));
const active = [];
let unexpected;
function checkLive() {
  if (unexpected) throw unexpected;
}
async function measure(phase, round, extra={}) {
  checkLive();
  const start = Date.now();
  const stats = resourceUsage();
  const values = {};
  for (const k of Object.keys(stats)) values[k] = Number(stats[k]);
  await sleep(240);
  checkLive();
  console.log(JSON.stringify({phase,mode,round,start,end:Date.now(),count:active.length,...values,...extra}));
}
function open() {
  return new Promise((resolve,reject) => {
    const controller = new AbortController();
    const config = {...options,signal:controller.signal};
    const socket = secure ? tls.connect(config) : net.connect(config);
    function premature(err) {
      if (controller.signal.aborted) return;
      unexpected ??= err;
      reject(err);
    }
    const closed = new Promise(done => socket.on('close',() => {
      if (!controller.signal.aborted) premature(Error('premature close'));
      done();
    }));
    socket.on('error',premature);
    socket.on(secure?'secureConnect':'connect',() => {
      active.push({controller,closed});
      resolve();
    });
  });
}
await sleep(700);
await measure('idle',-1);
for (let r=-1; r<Number(repeats); ++r) {
  for (const n of steps.split(',').map(Number)) {
    while (active.length < n) await open();
    await measure('hold',r);
  }
  checkLive();
  const begin = performance.now();
  const all = active.splice(0);
  for (const item of all) item.controller.abort();
  await Promise.all(all.map(item => item.closed));
  const abortMs = performance.now()-begin;
  all.length = 0;
  await sleep(30);
  await measure('closed',r,{abortMs});
}
