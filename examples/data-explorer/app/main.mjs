// SPDX-License-Identifier: MIT
import {readFileSync} from 'node:fs';
import {Buffer} from 'node:buffer';
import process from 'node:process';
import {URL} from 'node:url';
import {createDesktop} from 'qaplet:desktop';
import {openResource} from 'qaplet:fs';
import index from './asset-index.mjs';
import {begin} from './search.mjs';

const flag = key => process.argv.find(arg => arg.startsWith('--' + key + '='))?.slice(key.length + 3);
const files = new Map();
for (const [route, name, mime] of [['/', 'index.html', 'text/html'], ['/ui.css', 'ui.css', 'text/css'],
                                  ['/ui.js', 'ui.js', 'text/javascript']]) {
  files.set(route, [readFileSync(new URL('./' + name, import.meta.url)), mime + '; charset=utf-8']);
}

function requestBody(req) {
  return new Promise((resolve, reject) => {
    const chunks = [];
    let size = 0;
    req.on('data', chunk => {
      size += chunk.length;
      if (size <= 1024) chunks.push(chunk);
    });
    req.on('error', reject);
    req.on('end', () => {
      if (size > 1024) reject(Error('Query too long'));
      else resolve(Buffer.concat(chunks).toString('utf8'));
    });
  });
}

const file = await openResource(index, 'data', {positional: process.argv.includes('--positional')});
let job, session, closing = false;
function snapshot() {
  return {size: file.size, storage: file.info.external ? 'assets.qap' : 'Embedded',
    backend: file.info.backend, offset: String(file.info.offset), usage: file.resourceUsage(),
    id: job.id, start: job.start, position: job.position, state: job.state, error: job.error,
    rows: job.state === 'ready' ? job.rows : []};
}

async function finish() {
  closing = true;
  job?.cancel.abort();
  try { await job?.done; }
  finally { await file.close(); }
}

async function handle(req, res) {
  function send(code, bytes, type = 'text/plain; charset=utf-8') {
    if (res.closed) return;
    res.statusCode = code;
    res.setHeader('content-type', type);
    res.end(bytes);
  }
  const json = () => send(200, JSON.stringify(snapshot()), 'application/json');
  if (closing) return send(410, 'Session closed');
  if (req.method === 'GET') {
    if (files.has(req.url)) return send(200, ...files.get(req.url));
    if (req.url === '/status' && job) return json();
    if (job && req.url === '/export/' + job.id && job.state === 'ready' && job.rows.length) {
      res.setHeader('content-disposition', 'attachment; filename="page-' + job.start + '.jsonl"');
      return send(200, job.rows.join('\n') + '\n', 'application/x-ndjson');
    }
  }
  if (req.method === 'POST') {
    if (req.url === '/close') {
      send(200, 'Closing');
      closing = true;
      session?.close();
      return;
    }
    if (job && req.url === '/cancel/' + job.id) {
      job.cancel.abort();
      await job.done;
      return json();
    }
    if (req.url === '/search') {
      let query;
      try { query = JSON.parse(await requestBody(req)); }
      catch { return send(400, 'Invalid search'); }
      if (closing || job?.state === 'reading') return send(409, 'Already reading');
      if (typeof query?.filter !== 'string' || query.filter.length > 96 ||
          !Number.isSafeInteger(query.start) || query.start < 0 || query.start >= file.size)
        return send(400, 'Invalid filter or position');
      job = begin(file, query.start, query.filter, (job?.id || 0) + 1);
      return json();
    }
  }
  send(404, 'Unknown request');
}

try {
  session = await createDesktop({
    mode: flag('mode') || 'desktop', browserPath: flag('browser'), required: process.argv.includes('--required'),
    heartbeat: true, handle, onClose: finish
  });
  if (!session) {
    job = begin(file, Number(flag('start') || '0'), flag('filter') || '', 1);
    await job.done;
    console.log(JSON.stringify(snapshot()));
    if (job.state !== 'ready') process.exitCode = 1;
  } else {
    if (session.mode === 'headless') console.log(session.url);
    await session.done;
  }
} finally {
  await finish();
}
