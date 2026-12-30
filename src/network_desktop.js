// SPDX-License-Identifier: MIT
(function (http, childProcess, process, fs, os, path, Buffer, nonce, renewIdle, temporaryDirectory) {
  'use strict';

  const host = '127.0.0.1';
  const shutdownGrace = 2000;
  // Capture the timer pair before application code can replace the globals.
  const {setTimeout, clearTimeout} = globalThis;
  const random = () => Buffer.from(nonce()).toString('hex');
  const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
  const fail = (code, message) => Object.assign(new Error(message), {code});
  const browserError = () => fail('ERR_QAPLET_DESKTOP_BROWSER', 'No browser opened the application');

  function options(input) {
    if (!input || typeof input !== 'object' || Array.isArray(input))
      throw new TypeError('Expected Desktop options');
    const {mode = 'desktop', page = '/', html = '<!doctype html><title>Qaplet</title>',
           browserPath, handle, onClose, signal, heartbeat = false, required = false, open = ['desktop', 'browser'].includes(mode)} = input;
    if (!['desktop', 'browser', 'headless', 'cli'].includes(mode))
      throw fail('ERR_QAPLET_DESKTOP_MODE', 'Unknown desktop mode');
    if (input.host !== undefined && input.host !== host)
      throw fail('ERR_QAPLET_DESKTOP_HOST', 'Desktop requires loopback');
    if (input.port !== undefined && input.port !== 0)
      throw fail('ERR_QAPLET_DESKTOP_PORT', 'Desktop requires port zero');
    if (typeof page !== 'string' || !/^\/[A-Za-z0-9._-]*$/.test(page) || page.includes('..') || page === '/.')
      throw fail('ERR_QAPLET_DESKTOP_PATH', 'Expected a local page');
    if (typeof html !== 'string' || Buffer.byteLength(html) > 65536)
      throw fail('ERR_QAPLET_DESKTOP_LIMIT', 'Expected at most 64 KiB of HTML');
    if (handle !== undefined && typeof handle !== 'function')
      throw new TypeError('Expected a request handler');
    if (onClose !== undefined && typeof onClose !== 'function')
      throw new TypeError('Expected a close callback');
    if (browserPath !== undefined && (typeof browserPath !== 'string' || !path.isAbsolute(browserPath)))
      throw new TypeError('Expected an absolute browser path');
    if (typeof heartbeat !== 'boolean' || typeof open !== 'boolean' || typeof required !== 'boolean' ||
        (open && (mode === 'headless' || mode === 'cli')) || (required && !open))
      throw new TypeError('Inconsistent desktop mode');
    return {mode, page, html, handle, onClose, browserPath, signal, heartbeat, required, open};
  }

  function candidates(explicit) {
    if (explicit) return [explicit];
    if (process.platform === 'win32') {
      const roots = [process.env['ProgramFiles(x86)'], process.env.ProgramFiles,
        process.env.LOCALAPPDATA, 'C:\\Program Files (x86)', 'C:\\Program Files'];
      return [...new Set(['Microsoft/Edge/Application/msedge.exe', 'Google/Chrome/Application/chrome.exe']
        .flatMap(file => roots.filter(Boolean).map(root => path.join(root, file))))];
    }
    if (process.platform !== 'linux') return [];
    const dirs = (process.env.PATH || '/usr/bin:/usr/local/bin:/snap/bin').split(':');
    return ['google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser']
      .flatMap(name => dirs.filter(dir => path.isAbsolute(dir)).map(dir => path.join(dir, name)));
  }

  async function removeProfile(profile) {
    // A browser may release its last Windows file handles shortly after exit.
    for (let n = 0; ; n++) {
      try { temporaryDirectory(profile, false); return; }
      catch (error) {
        if (n === 8) throw error;
        try { await wait(125); } catch { /* Timer quota exhausted. Still retry removal. */ }
      }
    }
  }

  async function launch(file, mode, url, opened) {
    const profile = path.resolve(os.tmpdir(), 'qaplet-desktop-' + random());
    temporaryDirectory(profile, true);
    let child;
    try {
      const args = ['--user-data-dir=' + profile, '--no-first-run', '--no-default-browser-check',
        '--guest', '--disable-sync', '--disable-background-mode', '--disable-background-networking',
        ...(mode === 'desktop' ? ['--app=' + url] : ['--new-window', url])];
      child = childProcess.spawn(file, args, {stdio: 'ignore'});
    } catch {
      await removeProfile(profile);
      return;
    }
    let closing = false, closed = false, spawned = false, failedStart = false, exited = false, timer, identity;
    const joined = new Promise(resolve => {
      child.once('spawn', () => { spawned = true; });
      child.once('error', () => { failedStart = !spawned && child.pid === undefined; });
      child.once('exit', () => { exited = true; });
      child.once('close', () => { closed = true; resolve(false); });
    });
    function cancelIdentity() {
      closing = true;
      if (identity) clearTimeout(identity);
      identity = undefined;
    }
    async function stop() {
      cancelIdentity();
      if (!exited && !failedStart) child.kill('SIGKILL');
      await joined;
      if (!exited && !failedStart)
        throw fail('ERR_QAPLET_DESKTOP_BROWSER_EXIT', 'Browser exit not confirmed');
      await removeProfile(profile);
    }
    // Transfer ownership only after the browser has loaded the local page.
    // Timer allocation can fail after the child is already running.
    let transferred = false;
    try {
      const ready = await Promise.race([opened, joined,
        new Promise(resolve => { timer = setTimeout(resolve, 12000, false); })]);
      if (!ready || closed) return;
      // The first response can finish before the browser displays its window.
      // A missing shell identity must not prevent the page from running.
      if (mode === 'desktop' && childProcess.identify) {
        try {
          identity = setTimeout(() => {
            if (!closing && !closed && !exited) childProcess.identify(child);
          }, 650);
        } catch { /* No timer capacity. Use the browser's window identity. */ }
      }
      transferred = true;
      return {mode, file, pid: child.pid, profile, joined, cancelIdentity, stop};
    } finally {
      if (timer) clearTimeout(timer);
      if (!transferred) await stop();
    }
  }

  function send(res, status, body, type = 'text/plain') {
    res.statusCode = status;
    res.setHeader('content-type', type + ';charset=utf-8');
    res.end(body);
  }

  async function notifyClose(onClose, reason) {
    if (!onClose) return;
    const pending = onClose(reason);
    if (pending === undefined) return;
    // Bound only application work. The child join and profile removal
    // still own completion, and a late callback rejection stays observed.
    let timer;
    try {
      await Promise.race([pending, new Promise((_, reject) => {
        timer = setTimeout(() => reject(fail('ERR_QAPLET_DESKTOP_CLOSE_TIMEOUT',
          'Desktop close callback timed out')), shutdownGrace);
      })]);
    } finally {
      if (timer) clearTimeout(timer);
    }
  }

  async function createDesktop(input = {}) {
    const opts = options(input);
    if (opts.mode === 'cli') return null;

    const clients = new Set();
    const server = http.createServer();
    function newLaunch() {
      const ticket = {start: opts.page + '?token=' + random(), prefix: '/' + random(), claimed: false};
      ticket.ready = new Promise(resolve => { ticket.opened = resolve; });
      return ticket;
    }
    let ticket = newLaunch(), browser, heartbeat, unlisten;
    let mode = 'headless', closing = false, cancelled = false, published = false;
    let finish, failed;
    const done = new Promise((resolve, reject) => { finish = resolve; failed = reject; });

    function drain() {
      const destroy = () => { for (const socket of clients) socket.destroy(); };
      return new Promise(resolve => {
        let timer;
        server.close(() => { if (timer) clearTimeout(timer); resolve(); });
        if (clients.size) {
          try { timer = setTimeout(destroy, shutdownGrace); }
          catch { destroy(); }
        }
      });
    }

    function shutdown(reason) {
      if (!closing) {
        closing = true;
        browser?.cancelIdentity();
        unlisten?.();
        if (heartbeat) clearTimeout(heartbeat);
        // Stop admitting work before notifying the application. A failing
        // callback must never skip the browser join or profile removal.
        const release = drain().finally(() => browser?.stop());
        const notify = Promise.resolve().then(() => notifyClose(opts.onClose, reason));
        Promise.allSettled([release, notify]).then(results => {
          const error = results.find(result => result.status === 'rejected');
          if (error) failed(error.reason);
          else finish();
        });
      }
      return done;
    }

    const close = () => shutdown('close');

    function renew() {
      if (!opts.heartbeat || !browser || closing) return;
      // Allow refreshes and the one-minute timer cadence of background tabs.
      if (heartbeat) heartbeat.refresh();
      else heartbeat = setTimeout(() => { shutdown('heartbeat'); }, 180000);
    }

    function abort() {
      cancelled = true;
      if (published) shutdown('abort');
      else ticket.opened(false);
    }

    function checkCancelled() {
      if (cancelled || opts.signal?.aborted) throw fail('ABORT_ERR', 'Desktop startup cancelled');
    }

    server.on('connection', socket => {
      clients.add(socket);
      socket.once('close', () => clients.delete(socket));
    });
    // This API serves HTTP and SSE only. Never transfer an upgraded socket.
    server.on('upgrade', (_, socket) => socket.destroy());
    await new Promise((resolve, reject) => {
      server.once('error', reject);
      server.listen(0, host, () => { server.removeListener('error', reject); resolve(); });
    });
    const address = host + ':' + server.address().port;
    const origin = 'http://' + address;

    server.on('request', async (req, res) => {
      try {
        res.setHeader('cache-control', 'no-store');
        res.setHeader('referrer-policy', 'no-referrer');
        res.setHeader('x-content-type-options', 'nosniff');
        res.setHeader('x-dns-prefetch-control', 'off');
        res.setHeader('content-security-policy',
          "default-src 'self'; connect-src 'self'; base-uri 'none'; object-src 'none'; " +
          "worker-src 'none'; frame-src 'none'; frame-ancestors 'none'; form-action 'none'");
        const {host: authority, origin: from, 'sec-fetch-site': site} = req.headers;
        const read = req.method === 'GET' || req.method === 'HEAD';
        if (closing || cancelled || authority !== address || !(from === origin || (read && from === undefined)) ||
            (site !== undefined && site !== 'same-origin' && site !== 'none'))
          return send(res, 403, 'Forbidden');
        if (!ticket.claimed && req.method === 'GET' && req.url === ticket.start) {
          ticket.claimed = true;
          res.setHeader('location', ticket.prefix + opts.page);
          return send(res, 303, '');
        }
        if (!ticket.claimed || !req.url.startsWith(ticket.prefix + '/')) return send(res, 403, 'Forbidden');
        req.url = req.url.slice(ticket.prefix.length);
        if (!/^\/[A-Za-z0-9._/-]*$/.test(req.url) || req.url.includes('//') || req.url.includes('..'))
          return send(res, 400, 'Invalid path');
        if (opts.heartbeat && req.method === 'POST' && req.url === '/__qaplet/heartbeat') {
          renew();
          return send(res, 204, '');
        }
        if (req.method === 'GET' && req.url === opts.page) {
          const current = ticket;
          res.once('finish', () => {
            if (current !== ticket || closing || res.statusCode !== 200) return;
            current.opened(true);
            renew();
          });
        }
        if (opts.handle) return await opts.handle(req, res);
        if (req.method === 'GET' && req.url === opts.page) return send(res, 200, opts.html, 'text/html');
        send(res, 404, 'Not found');
      } catch {
        if (!res.closed && !res.headersSent) send(res, 500, 'Request failed');
        else if (!res.closed) res.socket.destroy();
      }
    });

    try {
      if (opts.signal != null) unlisten = renewIdle.observeAbort(opts.signal, abort);
      checkCancelled();
      if (opts.open) {
        const files = candidates(opts.browserPath).filter(file => fs.existsSync(file));
        const modes = opts.mode === 'desktop' && !opts.required ? ['desktop', 'browser'] : [opts.mode];
        for (const attempt of modes) {
          for (const file of files) {
            browser = await launch(file, attempt, origin + ticket.start, ticket.ready);
            checkCancelled();
            if (browser) break;
            // Never reuse a token or path from a failed browser, even if
            // that browser only consumed the redirect and then exited.
            ticket = newLaunch();
          }
          if (browser) break;
        }
        if (browser) {
          mode = browser.mode;
          renew();
          browser.joined.then(() => { shutdown('browser'); });
        } else if (opts.required) throw browserError();
      }
      const owner = browser && Object.freeze({file: browser.file, pid: browser.pid, profile: browser.profile});
      published = true;
      return Object.freeze({mode, address, url: origin + ticket.start, browser: owner, close, done});
    } catch (error) {
      try { await shutdown(cancelled ? 'abort' : 'startup'); }
      catch (cleanup) {
        // A failed required launch or startup cancellation must keep its
        // public error code even when the application also fails to close.
        if (error?.code !== 'ERR_QAPLET_DESKTOP_BROWSER' && error?.code !== 'ABORT_ERR') throw cleanup;
        error.cause = cleanup;
      }
      throw error;
    }
  }

  return {desktop: {createDesktop}};
})
