// SPDX-License-Identifier: MIT
import {createDesktop} from 'qaplet:desktop';
import {get} from 'node:http';
import {platform} from 'node:process';

function check(ok, name) { if (!ok) throw new Error(name); }
async function rejects(opts, code) {
  try { await createDesktop(opts); }
  catch (error) { check(error.code === code, code); return; }
  throw new Error('Expected ' + code);
}

function request(url, headers = {}) {
  return new Promise((resolve, reject) => {
    const req = get(url, {headers}, res => {
      let body = '';
      res.on('data', chunk => { body += chunk.toString(); });
      res.on('end', () => resolve({status: res.statusCode, path: res.headers.location, body}));
    });
    req.on('error', reject);
  });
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
const controller = new AbortController();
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
let reachable = false;
try { await request(third.url); reachable = true; } catch {}
check(!reachable, 'listener released on callback error');
console.log('desktop ok');
