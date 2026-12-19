// SPDX-License-Identifier: MIT
import {Buffer} from 'node:buffer';

function check(ok, label) { if (!ok) throw Error(label); }
function rejects(fn, label) {
  try { fn(); } catch (err) { if (err instanceof TypeError) return; throw err; }
  throw Error(label);
}
const url = 'https://localhost/check';
const controller = new AbortController();
const root = Buffer.from('root');
const request = new Request(url, {method:'POST', headers:{tag:'initial'},
  body:Buffer.from('!snapshot!').subarray(1, 9), signal:controller.signal, ca:root});
const copy = request.clone();
request.headers.set('tag', 'changed');
root.fill(0);
check(copy.ca.toString() === 'root' && copy.headers.get('tag') === 'initial', 'mutable options');
check(copy.url === url && copy.method === 'POST', 'request identity');
const reader = request.body.getReader();
rejects(() => request.clone(), 'locked');
const first = await reader.read();
first.value.fill(0);
reader.releaseLock();
rejects(() => request.clone(), 'used');
check(!copy.bodyUsed && await copy.text() === 'snapshot', 'independent body');
controller.abort();
check(copy.signal.aborted, 'abort propagation');
const raw = new Uint8Array([65, 66]);
const rawCopy = new Request(url, {ca:raw.buffer}).clone();
raw.fill(0);
check(rawCopy.ca.toString() === 'AB', 'raw CA alias');
const empty = new Request(url, {method:'POST', body:''}).clone();
check(empty.body !== null && await empty.text() === '', 'empty body');
check(new Request(url).clone().body === null, 'null body');

const data = {count:4};
const event = new MessageEvent('message', {data, origin:'https://localhost', lastEventId:'17'});
const target = new EventTarget();
let observed;
target.addEventListener('message', e => { observed = e; });
target.dispatchEvent(event);
check(observed === event && event instanceof Event && event.data === data &&
      event.origin === 'https://localhost' && event.lastEventId === '17' &&
      event.source === null && event.ports.length === 0, 'message fields');
rejects(() => new MessageEvent('message', {ports:[{}]}), 'ports');
const ports = [{}];
rejects(() => new MessageEvent('message', {
  ports, get data() { ports.length = 0; throw Error('premature data'); }
}), 'validate ports before reading payload');
rejects(() => new MessageEvent('message', {
  source:{}, get ports() { throw Error('premature ports'); }
}), 'validate source first');
let reads = 0;
new MessageEvent('message', {
  get origin() { ++reads; return 'https://localhost'; },
  get ports() { ++reads; return []; },
  get lastEventId() { ++reads; return '18'; }
});
check(reads === 3, 'repeated event option access');
// Buffered network input keeps its original cancellation policy even after EOF.
const http = await import('node:http');
const server = http.createServer((req, res) => res.end('incoming'));
await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
try {
  const cancel = new AbortController();
  const res = await fetch('http://127.0.0.1:' + server.address().port, {signal:cancel.signal});
  const wrapped = new Request(url, {method:'POST', body:res.body});
  for (let i = 0; i < 300 && !wrapped.body.done; ++i)
    await new Promise(resolve => setTimeout(resolve, 3));
  check(wrapped.body.done, 'response EOF');
  cancel.abort();
  rejects(() => wrapped.clone(), 'aborted buffered response');
  check(await wrapped.text().then(() => false, () => true), 'abort lost');
} finally { await new Promise(resolve => server.close(resolve)); }
console.log('request and event ok');
