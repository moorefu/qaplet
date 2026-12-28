// SPDX-License-Identifier: MIT
// The Desktop service and the browser's local picker share a bounded reader.
const page = 10;
const maxRecord = 8192;
const windowBytes = 65536;
const decoder = new TextDecoder('utf-8', {fatal: true, ignoreBOM: true});

function csvFields(raw, at) {
  const fields = [];
  const fail = () => { throw Error('Check CSV quotes at byte ' + at + '.'); };
  let start = 0;
  for (;;) {
    let value;
    if (raw[start] === '"') {
      let end = ++start;
      for (;;) {
        end = raw.indexOf('"', end);
        if (end < 0) fail();
        if (raw[end + 1] !== '"') break;
        end += 2;
      }
      value = raw.slice(start, end).replace(/""/g, '"');
      start = end + 1;
      if (start !== raw.length && raw[start] !== ',') fail();
    } else {
      let end = raw.indexOf(',', start);
      if (end === -1) end = raw.length;
      value = raw.slice(start, end);
      if (/["\r\n]/.test(value)) fail();
      start = end;
    }
    fields.push(value);
    if (fields.length > 128) throw Error('CSV exceeds 128 fields per record.');
    if (start === raw.length) return fields;
    ++start;
  }
}

// Doubled quotes toggle twice, including across block boundaries. Validate
// the actual field syntax separately, once the complete record is available.
function recordEnd(bytes, start, csv) {
  if (!csv) return bytes.indexOf(10, start);
  let quoted = false;
  for (let i = start; i < bytes.length; i++) {
    if (bytes[i] === 34) quoted = !quoted;
    if (bytes[i] === 10 && !quoted) return i;
  }
  return -1;
}

// ASCII bytes and UTF-16 indices agree. Decode once per window in bounded
// calls. Any high bit requires the strict record decoder below, including
// when a multibyte sequence spans reads or an invalid record follows a page.
function asciiWindow(bytes) {
  let text = '';
  for (let i = 0; i < bytes.length; i += 4096) {
    const chunk = String.fromCharCode.apply(null, bytes.subarray(i, i + 4096));
    if (/[\x80-\xff]/.test(chunk)) return;
    text += chunk;
  }
  return text;
}

// Await per block. An async yield for every row exhausts the runtime's
// dispatch budget long before reaching the end of a normal dataset.
async function records(file, start, options, visit) {
  let carry = new Uint8Array(0);
  for (let position = start; position < file.size;) {
    if (options.signal.aborted) return false;
    const block = await file.readAt(position, windowBytes, options);
    if (!block.length) throw Error('File changed while reading. Open it again.');
    const base = position - carry.length;
    position += block.length;
    let bytes = block;
    if (carry.length) {
      bytes = new Uint8Array(carry.length + block.length);
      bytes.set(carry);
      bytes.set(block, carry.length);
    }
    const ascii = asciiWindow(bytes);
    let at = 0;
    while (at < bytes.length) {
      let end = recordEnd(bytes, at, file.csv);
      if (end === -1) {
        if (position < file.size) break;
        end = bytes.length;
      }
      const recordBytes = end - at;
      if (recordBytes > maxRecord) throw Error('Record exceeds 8 KiB at byte ' + (base + at) + '.');
      let raw;
      try { raw = ascii === undefined ? decoder.decode(bytes.subarray(at, end)) : ascii.slice(at, end); }
      catch { throw Error('Invalid UTF-8 at record starting at byte ' + (base + at) + '.'); }
      if (base + at === 0 && raw.startsWith('\uFEFF')) raw = raw.slice(1);
      const begin = base + at;
      at = Math.min(end + 1, bytes.length);
      if (!visit(raw, begin, base + at, recordBytes)) return false;
    }
    if (bytes.length - at > maxRecord) throw Error('Record exceeds 8 KiB at byte ' + (base + at) + '.');
    carry = bytes.subarray(at);
    // Keep the event loop available for cancellation and desktop heartbeats.
    await new Promise(resolve => setTimeout(resolve, 1));
  }
  return true;
}

export async function search(file, job) {
  const {signal} = job.cancel;
  const options = {signal};
  const query = job.filter.toLowerCase();
  const start = job.start;
  if (!Number.isSafeInteger(start) || start < 0 || start >= file.size ||
      (start && (await file.readAt(start - 1, 1, options))[0] !== 10))
    throw Error('Select a valid row boundary.');
  let cursor = start;
  let fields;
  if (file.csv) {
    let header;
    await records(file, 0, options, (raw, _, next, length) => {
      header = {raw, next, bytes: length - (raw.endsWith('\r') ? 1 : 0)};
      return false;
    });
    if (signal.aborted) return;
    if (!header || header.bytes > 1024) throw Error('Expected a CSV header of at most 1 KiB.');
    fields = csvFields(header.raw.replace(/\r$/, ''), 0);
    if (fields.some(key => !key.trim()) || new Set(fields).size !== fields.length)
      throw Error('CSV needs a unique, non-empty heading for each column.');
    cursor = Math.max(cursor, header.next);
  }
  const eof = await records(file, cursor, options, (raw, begin, next) => {
    job.position = next;
    if (signal.aborted) return false;
    if (fields) {
      const values = csvFields(raw.replace(/\r$/, ''), begin);
      if (fields.length !== values.length) throw Error('Wrong field count at byte ' + begin + '.');
      if (query && !values.some(value => value.toLowerCase().includes(query))) return true;
      const obj = Object.create(null);
      fields.forEach((key, i) => { obj[key] = values[i]; });
      const line = JSON.stringify(obj);
      if (new TextEncoder().encode(line).length > 12288)
        throw Error('CSV record expands beyond 12 KiB at byte ' + begin + '.');
      job.rows.push(line);
    } else {
      if (!raw.trim() || (query && !raw.toLowerCase().includes(query))) return true;
      let value;
      try { value = JSON.parse(raw); }
      catch { throw Error('Expected one JSON object per line. Check byte ' + begin + '.'); }
      if (!value || typeof value !== 'object' || Array.isArray(value)) throw Error('Expected JSON objects.');
      job.rows.push(raw);
    }
    return job.rows.length < page;
  });
  if (eof && !signal.aborted) job.position = file.size;
}

export function begin(file, start, filter, id) {
  const job = {id, start, filter, position: start, rows: [], state: 'reading', cancel: new AbortController()};
  job.done = search(file, job).then(() => {
    if (job.cancel.signal.aborted) job.state = 'cancelled';
    else job.state = 'ready';
  }, error => {
    job.rows = [];
    job.state = job.cancel.signal.aborted || error.code === 'ABORT_ERR' ? 'cancelled' : 'error';
    if (job.state === 'error') job.error = error.message;
  });
  return job;
}
