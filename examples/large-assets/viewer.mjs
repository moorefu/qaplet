// SPDX-License-Identifier: MIT
import {readFileSync} from 'node:fs';
import process from 'node:process';
import {URL} from 'node:url';
import {createDesktop} from 'qaplet:desktop';
import {openResource} from 'qaplet:fs';
import index from './index.mjs';

const flag = name => process.argv.find(arg => arg.startsWith('--' + name + '='))?.slice(name.length + 3);
const assets = new Map();
for (const [path, file, type] of [
  ['/', 'viewer.html', 'text/html'], ['/viewer.js', 'viewer.js', 'text/javascript'],
  ['/viewer.css', 'viewer.css', 'text/css']
]) assets.set(path, [readFileSync(new URL('./' + file, import.meta.url)), type]);

const source = await openResource(index, 'data', {positional: process.argv.includes('--positional')});
const pageBytes = 65536;
const pages = Math.ceil(source.info.size / pageBytes);
const metadata = JSON.stringify({...source.info, offset: String(source.info.offset), pageBytes, pages});
let session;
async function handle(req, res) {
  function send(status, body, type = 'text/plain') {
    res.statusCode = status;
    res.setHeader('content-type', type);
    res.end(body);
  }
  if (req.method === 'POST' && req.url === '/close') {
    send(200, 'OK');
    session?.close();
    return;
  }
  if (req.method !== 'GET') return send(405, 'Get only');
  if (assets.has(req.url)) return send(200, ...assets.get(req.url));
  if (req.url === '/info') return send(200, metadata, 'application/json');
  const requested = /^\/page\/(0|[1-9][0-9]{0,5})$/.exec(req.url);
  if (!requested) return send(404, 'Unknown page');
  const page = Number(requested[1]);
  if (page >= pages) return send(416, 'Outside the resource');
  const position = page * pageBytes;
  let bytes;
  try {
    bytes = await source.read(position, Math.min(pageBytes, source.info.size - position));
  } catch (error) {
    if (!res.closed) send(error.code === 'ERR_QAPLET_LIMIT' ? 429 : 500, 'Cannot verify this page');
    return;
  }
  if (!res.closed) send(200, bytes, 'application/octet-stream');
}

try {
  session = await createDesktop({
    mode: flag('mode') || 'desktop', browserPath: flag('browser'), required: process.argv.includes('--required'),
    heartbeat: true, handle, onClose: () => source.close()
  });
  if (!session) console.log(metadata);
  else {
    if (session.mode === 'headless') console.log(session.url);
    await session.done;
  }
} finally {
  await source.close();
}
