// SPDX-License-Identifier: MIT
// Manual loopback observation: require the platform to actually deliver large reads.
import net from 'node:net';
import {Buffer} from 'node:buffer';
import {resourceUsage} from 'qaplet:runtime';

const wait = () => new Promise(resolve => setTimeout(resolve, 3));
const check = (ok, message) => { if (!ok) throw Error(message); };
const rows = [];
async function measure(phase, live) {
  for (let i = 0; i < 300; i++) {
    await wait();
    const {networkSockets, nativeBytes, socketQueuedBytes} = resourceUsage();
    if (Number(networkSockets) === live && socketQueuedBytes === 0n) {
      rows.push({phase, live, native:Number(nativeBytes)});
      return Number(nativeBytes);
    }
  }
  throw Error('retirement deadline: ' + phase);
}
const block = Buffer.alloc(65536, 73);
const server = net.createServer(s => {
  s.on('data', () => {
    for (let i = 0; i < 6; i++) s.write(block);
  });
});
await new Promise((resolve, reject) => {
  server.on('error', reject);
  server.listen(0, '127.0.0.1', resolve);
});
const open = () => new Promise((resolve, reject) => {
  const s = net.connect({host:'127.0.0.1', port:server.address().port, family:4});
  s.on('error', reject);
  s.on('connect', () => resolve(s));
});
async function receive(s) {
  let received = 0, largest = 0;
  await new Promise(resolve => {
    s.on('data', chunk => {
      received += chunk.length;
      largest = Math.max(largest, chunk.length);
      if (received >= block.length * 6) resolve();
    });
    s.pause();
    s.write('!');
    setTimeout(() => s.resume(), 60);
  });
  check(largest > 16384 && largest <= 65536 && received === block.length * 6, 'bulk path not observed');
}
const warm = await open();
warm.end();
const base = await measure('warm', 1);
const a = await open(), b = await open();
const idle = await measure('two idle pairs', 5);
await receive(a);
const first = await measure('first bulk', 5);
await receive(b);
const both = await measure('two bulk', 5);
a.end();
const last = await measure('one bulk', 3);
b.end();
const end = await measure('retired', 1);
await new Promise(resolve => server.close(resolve));
await measure('closed', 0);
console.log(JSON.stringify(rows));
check(first - idle === 65536 && both === first && last >= base + 65536 && end === base,
      'unbalanced native read scratch');
