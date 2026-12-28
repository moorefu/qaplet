// SPDX-License-Identifier: MIT
import {readFileSync, writeFileSync} from 'node:fs';
import process from 'node:process';
import {URL} from 'node:url';
import {createDesktop} from 'qaplet:desktop';

const read = file => readFileSync(new URL('./' + file, import.meta.url));
const name = read('title.txt').toString().trim();
const args = process.argv.slice(2);

async function launch() {
  if (args.includes('--check')) {
    console.log(JSON.stringify({name, iconBytes: read('mark.png').length}));
    return;
  }
  if (args.includes('--supervised')) {
    // The external supervisor owns launch, shutdown and restart policy.
    const tick = () => console.log(name + ' healthy');
    const timer = setInterval(tick, 30000);
    process.once('SIGTERM', () => {
      clearInterval(timer);
      console.log(name + ' stopped');
    });
    tick();
    return;
  }
  const files = new Map([
    ['/', ['text/html; charset=utf-8', read('index.html')]],
    ['/start.js', ['text/javascript', read('start.js')]],
    ['/styles.css', ['text/css', read('styles.css')]],
    ['/mark.png', ['image/png', read('mark.png')]]
  ]);
  const app = await createDesktop({
    mode: 'desktop', required: true, heartbeat: true,
    browserPath: args.find(value => value.startsWith('--browser='))?.slice(10),
    handle(req, res) {
      const file = files.get(req.url);
      if (file && req.method === 'GET') {
        res.setHeader('content-type', file[0]);
        res.end(file[1]);
      } else if (req.url === '/close' && req.method === 'POST') {
        res.end('OK');
        app.close();
      } else {
        res.statusCode = 404;
        res.end('Not found');
      }
    }
  });
  await app.done;
}

try {
  await launch();
} catch (err) {
  process.exitCode = 1;
  const message = err.code === 'ERR_QAPLET_DESKTOP_BROWSER'
    ? 'Could not open the application. Check that Edge, Chrome or Chromium is installed.'
    : 'The application could not start or finish normally.';
  console.error(message);
  // Use a private, writable working directory. Never log a session token.
  try {
    writeFileSync(name + '-' + Date.now() + '.log', message + '\n', {flag:'wx'});
  } catch { /* A read-only directory leaves only the exit status. */ }
}
