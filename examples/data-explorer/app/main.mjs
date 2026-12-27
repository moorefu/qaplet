// SPDX-License-Identifier: MIT
import {readFileSync, lstatSync, promises} from 'node:fs';
import {Buffer} from 'node:buffer';
import process from 'node:process';
import {basename} from 'node:path';
import {resourceUsage} from 'qaplet:runtime';
import {URL} from 'node:url';
import {createDesktop} from 'qaplet:desktop';
import {openResource} from 'qaplet:fs';
import index from './asset-index.mjs';
import {begin} from './search.mjs';
import {referenceDownload} from './reference.mjs';

const flag = key => process.argv.find(arg => arg.startsWith('--' + key + '='))?.slice(key.length + 3);
const files = new Map();
for (const [route, name, mime] of [['/', 'index.html', 'text/html'], ['/ui.css', 'ui.css', 'text/css'],
                                  ['/search.mjs', 'search.mjs', 'text/javascript'],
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

// Host paths are accepted only from the process command line. No browser
// request can ask the service to open a path or enumerate a directory.
async function localFile(path, format) {
  if (!lstatSync(path).isFile()) throw Error('Choose a local regular file.');
  const handle = await promises.open(path, 'r');
  try {
    const stat = await handle.stat();
    if (!stat.isFile() || !Number.isSafeInteger(stat.size) || !stat.size)
      throw Error('Choose a non-empty local file with a safe integer size.');
    const size = stat.size;
    let reads = 0, readBytes = 0;
    return {
      size, csv: format === 'csv', label: basename(path), backend: 'Local file',
      async readAt(start, length, {signal}) {
        const bytes = Buffer.alloc(Math.min(size - start, length));
        for (let pos = 0; pos < bytes.length;) {
          if (signal.aborted) return bytes.subarray(0, 0);
          const result = await handle.read(bytes, pos, bytes.length - pos, BigInt(start + pos));
          if (!result.bytesRead) throw Error('File changed during the scan. Reopen it.');
          reads++;
          readBytes += result.bytesRead;
          pos += result.bytesRead;
        }
        return bytes;
      },
      resourceUsage: () => ({reads, readBytes, loaded: null, cachedBytes: 0, cacheBudget: 0}),
      close: () => handle.close()
    };
  } catch (error) {
    await handle.close();
    throw error;
  }
}

async function openInput() {
  const path = flag('file');
  const format = flag('format') ?? (/\.csv$/i.test(path) ? 'csv' : 'jsonl');
  if (!['csv', 'jsonl'].includes(format)) throw Error('Expected --format=csv or --format=jsonl.');
  if (path !== undefined) return localFile(path, format);
  const data = await openResource(index.sidecar ?? index, 'data', {positional});
  return {...data, csv: format === 'csv', label: data.info.external ? 'assets.qap' : 'Embedded',
    backend: data.info.backend};
}

const positional = process.argv.includes('--positional');
const file = await openInput();
let job, session, reader, reference, adapter, closing = false;
function snapshot() {
  const {engineBytes, nativeBytes} = resourceUsage();
  return {size: file.size, storage: file.label, format: file.csv ? 'CSV' : 'JSONL',
    memory: {engine: Number(engineBytes), native: Number(nativeBytes)},
    backend: file.backend, offset: String(file.info?.offset ?? 0), usage: file.resourceUsage(),
    reference: reference?.stats(),
    id: job.id, start: job.start, filter: job.filter, position: job.position, state: job.state, error: job.error,
    rows: job.state === 'ready' ? job.rows : []};
}

let shutdown;
function finish(reason) {
  return shutdown ??= (async () => {
    closing = true;
    job?.cancel.abort();
    try { await job?.done; }
    finally {
      try { await adapter?.onClose(reason); }
      finally {
        try { await file.close(); }
        finally { await reader?.close(); }
      }
    }
  })();
}

async function handle(req, res) {
  async function send(code, bytes, type = 'text/plain; charset=utf-8') {
    if (res.closed) return;
    res.statusCode = code;
    res.setHeader('content-type', type);
    // One bounded page can still exceed the HTTP server's per-write cap.
    // Slice encoded bytes, including when a UTF-8 character straddles writes.
    const data = typeof bytes === 'string' ? Buffer.from(bytes) : bytes;
    if (data.length <= 65536) return res.end(data);
    for (let at = 0; at < data.length; at += 65536) {
      if (res.closed) return;
      if (!res.write(data.subarray(at, at + 65536))) {
        await new Promise(resolve => {
          function resume() {
            res.off('drain', resume);
            res.off('close', resume);
            resolve();
          }
          res.once('drain', resume);
          res.once('close', resume);
        });
      }
    }
    if (!res.closed) res.end();
  }
  const json = () => send(200, JSON.stringify(snapshot()), 'application/json');
  if (closing) return send(410, 'Session closed');
  if (req.method === 'GET') {
    if (adapter && req.url === '/reference') return adapter.handle(req, res);
    if (files.has(req.url)) return send(200, ...files.get(req.url));
    if (req.url === '/status' && job) return json();
    if (job && req.url === '/export/' + job.id && job.state === 'ready' && job.rows.length) {
      res.setHeader('content-disposition', 'attachment; filename="page-' + job.start + '.jsonl"');
      return send(200, job.rows.join('\n') + '\n', 'application/x-ndjson');
    }
  }
  if (req.method === 'POST') {
    if (req.url === '/close') {
      closing = true;
      try { await send(200, 'Closing'); }
      finally { session?.close(); }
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
  return send(404, 'Unknown request');
}

try {
  if (index.sidecar) {
    // Only the mixed edition stages the shared Desktop streaming adapter.
    const {createDesktopHandler} = await import('./http.mjs');
    reader = await openResource(index, 'data', {positional});
    reference = referenceDownload(reader);
    if (reader.size > 256 * 1024 * 1024) throw Error('Reference exceeds the 256 MiB response limit.');
    adapter = createDesktopHandler({fetch: request => reference.response(request.signal), maxBodyBytes: 0});
  }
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
