// SPDX-License-Identifier: MIT
// Run with qaplet-one.com run --compat=node tests/fixtures/network/sse-bounds.mjs
import http from 'node:http';
import {Buffer} from 'node:buffer';

const full = 'x'.repeat(16384 - 'data:'.length);
const part = 'data:' + full;
const symbol = Buffer.from('二');
const server = http.createServer((req, res) => {
  res.setHeader('Content-Type','text/event-stream');
  if (req.url === '/lines') {
    res.write('\ufeffid: 42\r');
    res.write('\ndata: ');
    res.write(symbol.subarray(0,1));
    res.write(symbol.subarray(1));
    res.write('\r\n' + part);
    res.end('\r\rdata: second\n\ndata: ignored\n\n');
  } else if (req.url === '/line-over') {
    res.write(part);
    res.end('x\n\n');
  } else {
    // Four values with their newlines leave 16 UTF-16 units in the event.
    for (let i=0; i<4; i++) res.write(part + '\n');
    res.end('data:' + 'y'.repeat(req.url === '/event-over' ? 16 : 15) + '\n\n');
  }
});

await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
const base = 'http://127.0.0.1:' + server.address().port;
async function read(path, expected, error) {
  const seen = [];
  await new Promise((resolve, reject) => {
    const source = new EventSource(base + path, {timeout:5000});
    source.onmessage = e => {
      seen.push(e.data);
      if (path === '/lines' && e.lastEventId !== '42') reject(new Error('lost id'));
      if (seen.length >= expected.length) { source.close(); resolve(); }
    };
    source.onerror = e => {
      if (error && e.error instanceof RangeError && e.error.message === 'Invalid or excessive ' + error)
        resolve();
      else reject(e.error);
    };
  });
  if (seen.length !== expected.length || seen.some((s,i) => s !== expected[i]))
    throw new Error('Unexpected SSE delivery for ' + path);
}
try {
  await read('/lines', ['二\n' + full, 'second']);
  await read('/line-over', [], 'event line');
  await read('/event', [(full + '\n').repeat(4) + 'y'.repeat(15)]);
  await read('/event-over', [], 'event size');
} finally { await new Promise(resolve => server.close(resolve)); }
console.log('SSE line, event, UTF-8, CRLF and callback close passed');
