// SPDX-License-Identifier: MIT
// Run with Node from the repository root. Drive the actual Desktop factory
// with a controlled browser and hold the server's close barrier explicitly.
import {strict as assert} from 'node:assert';
import {EventEmitter} from 'node:events';
import {readFileSync} from 'node:fs';
import {runInNewContext} from 'node:vm';

const source = readFileSync('src/network_desktop.js', 'utf8');
for (const early of [true, false]) {
  const server = new EventEmitter();
  const socket = new EventEmitter();
  const child = new EventEmitter();
  const timers = new Set();
  let identified = 0, removed = 0, drained, exited = false;
  const factory = runInNewContext(source, {
    setTimeout(fn, ms) {
      const timer = {fn, ms};
      timers.add(timer);
      return timer;
    },
    clearTimeout(timer) { timers.delete(timer); },
  });
  server.listen = (_port, _host, cb) => cb();
  server.address = () => ({port: 1010});
  server.close = cb => { drained = cb; };
  child.pid = 123;
  child.kill = () => {
    exited = true;
    child.emit('exit');
    child.emit('close');
  };
  function request(url, status) {
    const res = new EventEmitter();
    res.setHeader = (key, value) => { res[key] = value; };
    res.end = () => res.emit('finish');
    server.emit('request', {url, method: 'GET', headers: {host: '127.0.0.1:1010'}}, res);
    assert.equal(res.statusCode, status);
    return res.location;
  }
  const browser = {
    identify(handle) { assert.equal(handle, child); identified++; },
    spawn(_file, args) {
      queueMicrotask(() => {
        child.emit('spawn');
        server.emit('connection', socket);
        const address = new URL(args.find(arg => arg.startsWith('--app=')).slice(6));
        request(request(address.pathname + address.search, 303), 200);
      });
      return child;
    },
  };
  const {desktop} = factory({createServer: () => server}, browser, {}, {existsSync: () => true},
    {tmpdir: () => '.'}, {isAbsolute: () => true, resolve: () => 'profile'}, Buffer,
    () => Buffer.alloc(16), {}, (_profile, create) => { if (!create) removed++; });
  const app = await desktop.createDesktop({browserPath: '/browser'});
  const action = [...timers].find(item => item.ms === 650);
  assert.ok(action);
  if (!early) {
    timers.delete(action);
    action.fn();
  }
  const done = app.close();
  assert.equal(timers.has(action), false);
  assert.equal(exited, false);
  assert.equal(removed, 0);
  assert.equal(identified, early ? 0 : 1);
  socket.emit('close');
  drained();
  await done;
  assert.equal(exited, true);
  assert.equal(removed, 1);
  assert.equal(timers.size, 0);
}
console.log('PASS identity cancellation before drain and post-identity shutdown');
