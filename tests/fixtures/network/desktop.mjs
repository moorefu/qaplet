// SPDX-License-Identifier: MIT
import desktop, {createDesktop as launch} from 'qaplet:desktop';
import {get} from 'node:http';
import {platform} from 'node:process';

const control = new AbortController();
const controller = new AbortController();
const requests = new Set();
const createDesktop = options => launch({signal: control.signal, ...options});

function check(ok, name) { if (!ok) throw new Error(name); }
async function rejects(opts, code) {
  try { await createDesktop(opts); }
  catch (error) { check(error.code === code, code); return; }
  throw new Error('Expected ' + code);
}

function request(url, headers = {}, timeout = 3000) {
  return new Promise((resolve, reject) => {
    let settled = false;
    const req = get(url, {headers}, res => {
      let body = '';
      res.on('error', fail);
      res.on('aborted', interrupted);
      res.on('close', interrupted);
      res.on('data', chunk => { body += chunk.toString(); });
      res.on('end', () => {
        settled = true;
        clearTimeout(timer);
        resolve({status: res.statusCode, path: res.headers.location, body});
      });
    });
    function fail(error) {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      reject(error);
      req.destroy();
    }
    function interrupted() { fail(Error('Interrupted desktop response')); }
    requests.add(req);
    req.on('error', fail);
    req.on('close', () => { requests.delete(req); interrupted(); });
    const timer = setTimeout(() => fail(Error('Desktop request timed out')), timeout);
  });
}

async function exercise() {
  check(desktop.createDesktop === launch, 'default and named desktop factory');
  for (const options of [{mode: 'cli', open: true}, {mode: 'headless', required: true},
      {open: false, required: true}]) {
    let failure;
    try { await createDesktop(options); } catch (error) { failure = error; }
    check(failure instanceof TypeError && failure.message === 'Inconsistent desktop mode', 'invalid window options');
  }
  check(await createDesktop({mode: 'cli'}) === null, 'CLI must not open a server');
  await rejects({host: 'localhost'}, 'ERR_QAPLET_DESKTOP_HOST');
  await rejects({port: 42}, 'ERR_QAPLET_DESKTOP_PORT');
  await rejects({page: '//elsewhere'}, 'ERR_QAPLET_DESKTOP_PATH');
  const missing = platform === 'win32' ? 'C:\\nonexistent-qaplet-browser.exe' : '/nonexistent-qaplet-browser';
  await rejects({browserPath: missing, required: true}, 'ERR_QAPLET_DESKTOP_BROWSER');

  // A missing explicit browser must not silently open a different installation.
  await rejects({mode: 'browser', browserPath: missing, required: true}, 'ERR_QAPLET_DESKTOP_BROWSER');
  const fallback = await createDesktop({mode: 'browser', browserPath: missing});
  try {
    check(fallback.mode === 'headless' && fallback.browser === undefined, 'manual window fallback');
    check((await request(fallback.url, {'sec-fetch-site': 'cross-site'})).status === 403, 'cross-site launch');
    check((await request(fallback.url)).status === 303, 'blocked caller must not consume launch');
  } finally { await fallback.close(); }

  const first = await createDesktop({browserPath: missing, html: 'Desktop'});
  const reasons = [];
  const second = await createDesktop({mode: 'headless', async onClose(reason) {
    await new Promise(resolve => setTimeout(resolve, 10));
    reasons.push(reason);
  }});
  try {
    check(first.mode === 'headless' && first.address !== second.address, 'fallback, isolation');
    check((await request(first.url, {origin: 'null'})).status === 403, 'origin');
    const opened = await request(first.url);
    check(opened.status === 303 && opened.path, 'launch');
    check((await request(first.url)).status === 403, 'one use');
    const page = 'http://' + first.address + opened.path;
    check((await request(page)).body === 'Desktop', 'page');
    check((await request(page)).body === 'Desktop', 'refresh');
    check((await request(page, {origin: 'http://' + second.address})).status === 403, 'foreign port');
    check((await request(page, {'sec-fetch-site': 'same-site'})).status === 403, 'same-site peer');
    check((await request('http://' + second.address + opened.path)).status === 403, 'wrong session');
  } finally {
    check(first.close() === first.close(), 'idempotent shutdown');
    await Promise.all([first.done, second.close()]);
  }
  check(reasons.join() === 'close', 'done waits for the application');
  const third = await createDesktop({mode: 'headless', signal: controller.signal, onClose(reason) {
    reasons.push(reason);
    throw new Error('Cleanup failed');
  }});
  controller.abort();
  try {
    await third.done;
    throw new Error('Expected cleanup failure');
  } catch (error) { check(error.message === 'Cleanup failed', 'cleanup failure'); }
  check(reasons.join() === 'close,abort' && third.close() === third.done, 'one callback on abort');
  let refused;
  try { await request(third.url); } catch (error) { refused = error; }
  check(refused?.message === 'ECONNREFUSED', 'listener released on callback error: ' + refused);

  const stalled = await createDesktop({mode: 'headless', handle(req, res) {
    if (req.url === '/headers') {
      check(!req.aborted && req.headers.host === stalled.address, 'request state');
      check(req.on('data', () => {}).once('aborted', () => {}) === req, 'request chaining');
      check(!res.headersSent && !res.writableEnded && !res.closed, 'fresh response');
      check(res.setHeader('content-type', 'text/plain').once('finish', () => {}) === res, 'response chaining');
      return res.end(res.getHeader('content-type'));
    }
    res.write('incomplete');
    if (req.url === '/interrupt') setTimeout(() => res.socket.destroy(), 50);
  }});
  try {
    const {path} = await request(stalled.url);
    const page = 'http://' + stalled.address + path;
    check((await request(page + 'headers')).body === 'text/plain', 'response headers');
    for (const [suffix, limit, message] of [['', 500, 'Desktop request timed out'],
        ['interrupt', 3000, 'Interrupted desktop response']]) {
      let caught;
      try { await request(page + suffix, {}, limit); } catch (error) { caught = error; }
      check(caught?.message === message, 'Expected ' + message + ', received ' + caught);
    }
  } finally { await stalled.close(); }
  console.log('desktop ok');
}

let watchdog;
try {
  const deadline = new Promise((_, reject) => {
    watchdog = setTimeout(() => reject(Error('Desktop fixture exceeded 12 seconds')), 12000);
  });
  await Promise.race([exercise(), deadline]);
} finally {
  clearTimeout(watchdog);
  control.abort();
  controller.abort();
  for (const request of requests) request.destroy();
}
