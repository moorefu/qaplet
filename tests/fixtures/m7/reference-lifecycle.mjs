// SPDX-License-Identifier: MIT
// Run with the shared streaming adapter staged at examples/desktop-shared/http.mjs.
// Real loopback requests, with controlled header rejection and final write timing.
import {createServer} from 'node:http';
import {createDesktopHandler} from '../../../examples/desktop-shared/http.mjs';
import {referenceDownload} from '../../../examples/data-explorer/app/reference.mjs';

let reads = 0;
const file = {
  size: 4,
  async readAt() { ++reads; return new Uint8Array([65, 66, 67, 68]); },
  resourceUsage() { return {reads}; }
};
const broken = referenceDownload(file), normal = referenceDownload(file);
const first = createDesktopHandler({fetch: req => broken.response(req.signal)});
const last = createDesktopHandler({fetch: req => normal.response(req.signal)});
const result = {};
let address, finished;
async function request(path) {
  const res = await fetch(address + path, {headers: {connection: 'close'}});
  const text = await res.text();
  if (res.status === 200 && text !== 'ABCD') throw Error('Wrong reference bytes');
  return res.status;
}
async function primary(path) {
  const handled = new Promise(resolve => { finished = resolve; });
  const status = await request(path);
  await handled;
  return status;
}

const server = createServer(async (req, res) => {
  const path = req.url;
  const adapter = path === '/header' || path === '/retry' ? first : last;
  if (path === '/header') {
    const set = res.setHeader.bind(res);
    res.setHeader = (key, value) => {
      if (key === 'content-length') throw Error('Injected header failure');
      return set(key, value);
    };
  }
  if (path === '/delayed') {
    // The adapter has seen EOF when it presents the final fixed-length write.
    const write = res.write.bind(res), end = res.end.bind(res);
    // Keep this tiny response out of the socket until the second probe.
    // Otherwise a fixed-length client could finish before the server does.
    let held;
    res.write = bytes => {
      held = bytes;
      request('/competing').then(status => {
        result.beforeDrain = status;
        res.emit('drain');
      }).catch(() => res.socket.destroy());
      return false;
    };
    res.end = () => {
      request('/competing').then(status => {
        result.beforeFinish = status;
        result.early = normal.stats().completed;
        write(held);
        end();
      }).catch(() => res.socket.destroy());
    };
  }
  await adapter.handle(req, res);
  if (path !== '/competing') finished();
});
await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
address = 'http://127.0.0.1:' + server.address().port;
try {
  result.header = await primary('/header');
  result.failed = broken.stats();
  result.retry = await primary('/retry');
  result.recovered = broken.stats();
  result.delayed = await primary('/delayed');
  result.finished = normal.stats();
} finally {
  await Promise.all([first.onClose(), last.onClose()]);
  await new Promise(resolve => server.close(resolve));
}
console.log(JSON.stringify(result));
if (result.header !== 502 || result.failed.busy || result.failed.usage.reads || result.failed.stopped !== 1 ||
    result.retry !== 200 || result.recovered.busy || result.recovered.completed !== 1 ||
    result.delayed !== 200 || result.beforeDrain !== 409 || result.beforeFinish !== 409 || result.early ||
    result.finished.busy || result.finished.completed !== 1)
  throw Error('Reference transfer lifetime mismatch ' + JSON.stringify(result));
