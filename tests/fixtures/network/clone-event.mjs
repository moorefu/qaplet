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
console.log('request and event ok');
