// SPDX-License-Identifier: MIT
// JSONL pages are bounded independently of the size of the file.
import {Buffer} from 'node:buffer';

const page = 10;
const maxLine = 8192;
const window = 65536;

export async function search(file, job) {
  const {signal} = job.cancel;
  const options = {signal};
  const query = job.filter.toLowerCase();
  const start = job.start;
  if (!Number.isSafeInteger(start) || start < 0 || start >= file.size ||
      (start && (await file.readAt(start - 1, 1, options))[0] !== 10))
    throw Error('Select a valid row boundary.');
  const decoder = new TextDecoder('utf-8', {fatal: true});
  let carry = Buffer.alloc(0);
  for (let position = start; position < file.size;) {
    const block = await file.readAt(position, window, options);
    const chunk = carry.length ? Buffer.concat([carry, block]) : block;
    const base = position - carry.length;
    position += block.length;
    let at = 0;
    while (at < chunk.length) {
      let end = chunk.indexOf(10, at);
      if (end === -1) {
        if (chunk.length - at > maxLine) throw Error('Row exceeds 8 KiB.');
        if (position < file.size) break;
        end = chunk.length;
      }
      if (end - at > maxLine) throw Error('Row exceeds 8 KiB.');
      const raw = decoder.decode(chunk.subarray(at, end));
      at = Math.min(end + 1, chunk.length);
      job.position = base + at;
      if (!raw.trim() || (query && !raw.toLowerCase().includes(query))) continue;
      let value;
      try { value = JSON.parse(raw); }
      catch { throw Error('Expected one JSON object per line. Check byte ' + (base + end) + '.'); }
      if (!value || typeof value !== 'object' || Array.isArray(value)) throw Error('Expected JSON objects.');
      job.rows.push(raw);
      if (job.rows.length === page) return;
    }
    carry = chunk.subarray(at);
    // Yield to cancellation, heartbeat and other connections, even on a cache hit.
    if ((position - start) % (4 * window) === 0) await new Promise(resolve => setTimeout(resolve, 1));
  }
  job.position = file.size;
}

export function begin(file, start, filter, id) {
  const job = {id, start, filter, position: start, rows: [], state: 'reading', cancel: new AbortController()};
  job.done = search(file, job).then(() => {
    if (job.cancel.signal.aborted) job.state = 'cancelled';
    else job.state = 'ready';
  }, error => {
    job.rows = [];
    job.state = error.code === 'ABORT_ERR' ? 'cancelled' : 'error';
    if (job.state === 'error') job.error = error.message;
  });
  return job;
}
