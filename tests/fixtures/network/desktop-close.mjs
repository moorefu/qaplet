// SPDX-License-Identifier: MIT
// Real timers, real listeners, no browser required. Exercise each shutdown
// independently so an unresolved application promise cannot stall the fixture.
import {createDesktop} from 'qaplet:desktop';
import {get} from 'node:http';
import {platform} from 'node:process';

function check(ok, label) { if (!ok) throw Error(label); }
const timeout = 'ERR_QAPLET_DESKTOP_CLOSE_TIMEOUT';
const missing = platform === 'win32' ? 'C:\\nonexistent-qaplet-browser.exe' : '/nonexistent-qaplet-browser';
const observations = {};
async function failure(promise) {
  try { await promise; }
  catch (error) { return error; }
  throw Error('Expected rejection');
}

async function run(name, first, callback) {
  const reasons = [];
  const control = new AbortController();
  const opts = {
    signal: control.signal,
    onClose(reason) { reasons.push(reason); return callback(); }
  };
  let session, result, started;
  if (first === 'startup') {
    started = performance.now();
    result = createDesktop({...opts, required: true, browserPath: missing});
  } else {
    session = await createDesktop({...opts, mode: 'headless'});
    started = performance.now();
    if (first === 'abort') control.abort();
    result = session.close();
    control.abort();
    check(result === session.done && result === session.close(), name + ' promise identity');
  }
  const error = name === 'normal' ? await result : await failure(result);
  const elapsed = Math.round(performance.now() - started);
  check(reasons.join(',') === first, name + ' first reason');
  if (name === 'normal') check(elapsed >= 30 && elapsed < 1800, 'Normal callback duration');
  else if (name === 'throw') check(error.message === 'Cleanup failed' && elapsed < 1800, 'Callback error');
  else {
    if (first === 'startup') {
      check(error.code === 'ERR_QAPLET_DESKTOP_BROWSER' && error.cause?.code === timeout,
        'Preserve browser error and cleanup timeout');
    } else check(error.code === timeout, name + ' timeout code');
    check(elapsed >= 1900 && elapsed < 5500, name + ' elapsed');
  }
  if (session) {
    check(session.close() === result && reasons.length === 1, name + ' settled once');
    const reachable = await new Promise(resolve => {
      const request = get(session.url, response => { response.resume(); resolve(true); });
      request.on('error', () => resolve(false));
    });
    check(!reachable, name + ' listener released');
  }
  observations[name] = {first, elapsed, error: error?.code || error?.message, cause: error?.cause?.code};
}

let watchdog, lateReject;
const never = () => new Promise(() => {});
try {
  const limit = new Promise((_, reject) => {
    watchdog = setTimeout(() => reject(Error('Desktop shutdown exceeded 6 seconds')), 6000);
  });
  await Promise.race([Promise.all([
    run('normal', 'close', () => new Promise(resolve => setTimeout(resolve, 50))),
    run('throw', 'abort', () => { throw Error('Cleanup failed'); }),
    run('stalled', 'close', never),
    run('late', 'abort', () => new Promise((_, reject) => { lateReject = reject; })),
    run('startup', 'startup', never)
  ]), limit]);
  lateReject(Error('Too late'));
  await new Promise(resolve => setTimeout(resolve, 20));
} finally { clearTimeout(watchdog); }
console.log(JSON.stringify(observations));
