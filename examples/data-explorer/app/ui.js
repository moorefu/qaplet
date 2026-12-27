// SPDX-License-Identifier: MIT
import {begin} from './search.mjs';

const el = selector => document.querySelector(selector);
const text = (selector, value) => { el(selector).textContent = value; };
const count = number => number.toLocaleString('en-US');
const size = n => n < 1024 ? count(n) + ' B' : n >= 1048576 ? +(n / 1048576).toFixed(2) + ' MiB' : +(n / 1024).toFixed(1) + ' KiB';
const delay = ms => new Promise(resolve => setTimeout(resolve, ms));
const heartbeat = setInterval(() => fetch('__qaplet/heartbeat', {method: 'POST'}).catch(() => {}), 15000);
let generation = 0, job, busy = false, closing = false, historyPages = [0], filter = '';

let local, scan, download;

// Files chosen inside the window remain browser-owned. The application
// receives no path or file contents through an HTTP endpoint.
function fromPicker(file) {
  if (!/\.(csv|jsonl|ndjson)$/i.test(file.name)) throw Error('Choose a CSV or JSON Lines file.');
  if (!Number.isSafeInteger(file.size) || !file.size) throw Error('Choose a non-empty file.');
  const usage = {reads: 0, readBytes: 0, loaded: null, cachedBytes: 0, cacheBudget: 0};
  return {
    csv: /\.csv$/i.test(file.name), size: file.size, label: file.name, usage,
    async readAt(start, length) {
      const bytes = new Uint8Array(await file.slice(start, start + length).arrayBuffer());
      usage.reads++;
      usage.readBytes += bytes.length;
      return bytes;
    }
  };
}

function buttons() {
  const ready = job?.state === 'ready';
  el('#prev').disabled = busy || historyPages.length < 2;
  el('#next').disabled = busy || !ready || job.position >= job.size;
  el('#apply').disabled = el('#term').disabled = busy;
  el('#reset').disabled = busy;
  el('#cancel').hidden = !busy;
  el('#cancel').disabled = !job || job.state !== 'reading';
  el('#open').disabled = el('#original').disabled = busy;
  el('#original').hidden = !local;
  const link = el('#export');
  if (download) {
    URL.revokeObjectURL(download);
    download = undefined;
  }
  if (ready && job.rows.length && !busy) {
    if (local) {
      const page = new Blob([job.rows.join('\n') + '\n'], {type: 'application/x-ndjson'});
      download = URL.createObjectURL(page);
    }
    link.href = download || 'export/' + job.id;
    link.download = 'page-' + job.start + '.jsonl';
    link.setAttribute('aria-disabled', 'false');
  } else {
    link.removeAttribute('href');
    link.setAttribute('aria-disabled', 'true');
  }
}

function message(value, error = false) {
  el('thead').replaceChildren();
  el('tbody').replaceChildren();
  el('#message').hidden = false;
  el('#message').className = error ? 'error' : '';
  text('#message', value);
}

function labelFor(value) {
  if (value == null) return '—';
  if (typeof value !== 'object') return String(value);
  try { return JSON.stringify(value); }
  catch { return 'Nested value too deep to display'; }
}

function inspect(record, number) {
  const list = el('dl');
  list.replaceChildren();
  for (const [key, value] of Object.entries(record)) {
    const term = document.createElement('dt');
    term.textContent = key;
    const entry = document.createElement('dd');
    entry.textContent = labelFor(value);
    list.append(term, entry);
  }
  text('#record', 'Row ' + number + ' · ' + Object.keys(record).length + ' fields');
  el('#detail').showModal();
}

function table(lines) {
  if (!lines.length) return message('No matching rows. Clear the filter to view all records.');
  const rows = lines.map(line => JSON.parse(line));
  const keys = [...new Set(rows.flatMap(Object.keys))];
  const names = keys.slice(0, 16);
  text('#hint', 'Showing ' + names.length + ' of ' + keys.length +
    ' columns. Select a row for all fields. Export saves up to ten matches as JSON Lines.');
  el('#message').hidden = true;
  const header = el('thead').insertRow();
  const rowHeading = document.createElement('th');
  rowHeading.scope = 'col';
  rowHeading.textContent = '#';
  header.append(rowHeading);
  for (const name of names) {
    const cell = document.createElement('th');
    cell.scope = 'col';
    cell.textContent = name;
    header.append(cell);
  }
  for (const [idx, item] of rows.entries()) {
    const row = el('tbody').insertRow();
    const button = document.createElement('button');
    button.textContent = idx + 1;
    button.setAttribute('aria-label', 'Inspect row ' + (idx + 1));
    row.insertCell().append(button);
    row.onclick = () => inspect(item, idx + 1);
    for (const name of names) {
      const cell = row.insertCell();
      const value = Object.hasOwn(item, name) ? item[name] : null;
      const label = labelFor(value);
      if (name === 'state' && ['Normal', 'Review'].includes(label)) {
        const badge = document.createElement('span');
        badge.textContent = label;
        badge.className = label.toLowerCase();
        cell.append(badge);
      } else cell.textContent = label;
      cell.title = label;
    }
  }
  el('#grid').scrollTop = 0;
}

function display() {
  el('#reference').hidden = !job.reference;
  if (job.reference) text('#reference', 'Reference · ' + size(job.reference.size));
  text('#size', size(job.size));
  const verified = job.usage.loaded !== null;
  text('#source', job.storage);
  el('#source').title = job.storage;
  text('#format', job.format === 'CSV' ? 'CSV' : 'JSON LINES');
  text('#storage', verified ? 'Packaged · STORE' : 'Local · ' + job.format);
  text('#readLabel', verified ? 'VERIFIED' : 'BYTES READ');
  text('#verified', size(verified ? job.usage.loaded : job.usage.readBytes));
  text('#memoryLabel', local ? 'BROWSER HEAP' : 'RUNTIME');
  text('#memory', job.memory ? size(job.memory.engine + job.memory.native)
    : performance.memory ? size(performance.memory.usedJSHeapSize) : 'Unavailable');
  text('#memoryHint', local ? 'Shared JS estimate' : 'Engine + native');
  text('#backend', job.backend + ' · ' + count(job.usage.reads) + ' reads');
  text('#cache', verified ? size(job.usage.cachedBytes) + ' / ' + size(job.usage.cacheBudget) : 'Uncached');
  text('#position', 'Bytes ' + count(job.start) + ' – ' + count(Math.max(job.start, job.position - 1)));
  text('#page', 'Page ' + count(historyPages.length));
  el('progress').value = job.position / job.size;
  if (job.state === 'reading') {
    text('#status', 'Scanning ' + Math.floor(job.position * 100 / job.size) + '%');
  } else if (job.state === 'ready') {
    text('#status', job.rows.length + ' rows shown');
    table(job.rows);
  } else {
    const error = job.state === 'error';
    text('#status', error ? 'Cannot read' : 'Stopped');
    message(error ? job.error : 'Search cancelled. Enter a new filter or clear the search.', error);
  }
}

async function query(restore = false) {
  if (busy || closing) return;
  const current = ++generation;
  busy = true;
  job = undefined;
  buttons();
  message('Reading records…');
  text('#hint', 'Open local CSV or JSONL files without uploading them.');
  try {
    const body = JSON.stringify({filter, start: historyPages.at(-1)});
    if (local) {
      scan = begin(local, historyPages.at(-1), filter, current);
      while (current === generation) {
        job = {storage: local.label, size: local.size, usage: local.usage,
          format: local.csv ? 'CSV' : 'JSONL', backend: 'File API', ...scan};
        display();
        if (scan.state !== 'reading') break;
        buttons();
        // Keep only one timer per scan. Racing the same unresolved promise
        // for each refresh retains every handler until the entire scan ends.
        await delay(120);
      }
      return;
    }
    // On reload recover the server-owned scan without repeating it. Older
    // pages can still discover a pending job from a search conflict.
    const saved = globalThis.history?.state?.starts;
    let resume = restore && Array.isArray(saved);
    let response = resume ? await fetch('status') : await fetch('search', {method: 'POST', body});
    if (resume && response.status === 404) {
      resume = false;
      response = await fetch('search', {method: 'POST', body});
    }
    if (response.status === 409) {
      resume = true;
      response = await fetch('status');
    }
    while (current === generation) {
      if (!response.ok) throw Error('Search request failed.');
      const data = await response.json();
      if (current !== generation) return;
      if (resume && !job) {
        el('#term').value = filter = data.filter;
        historyPages = Array.isArray(saved) && saved[0] === 0 && saved.at(-1) === data.start &&
          saved.every((at, i) => Number.isSafeInteger(at) && (!i || at > saved[i - 1]))
          ? saved.slice() : [data.start];
      }
      if (!job) {
        // Browser history holds only byte offsets. Restrictions on history
        // writes should not prevent viewing or cancelling the current page.
        try { globalThis.history?.replaceState({starts: historyPages}, ''); } catch {}
      }
      job = data;
      display();
      if (job.state !== 'reading') break;
      buttons();
      await delay(120);
      if (current !== generation) return;
      response = await fetch('status');
    }
  } catch (error) {
    if (current === generation) {
      job = undefined;
      message(error.message + ' Please retry.', true);
      text('#status', 'Request failed');
    }
  } finally {
    if (current === generation) {
      busy = false;
      buttons();
    }
  }
}

el('#back').onclick = () => el('#detail').close();
el('#open').onclick = () => el('#picker').click();
el('#picker').onchange = () => {
  const file = el('#picker').files[0];
  el('#picker').value = '';
  if (!file || busy || closing) return;
  try { local = fromPicker(file); }
  catch (error) {
    text('#status', error.message);
    return;
  }
  el('#reset').click();
};
el('#original').onclick = () => {
  local = undefined;
  scan = undefined;
  el('#reset').click();
};
el('#search').onsubmit = event => {
  event.preventDefault();
  if (busy || closing) return;
  filter = el('#term').value;
  historyPages = [0];
  query();
};
el('#reset').onclick = () => {
  el('#term').value = '';
  el('#search').requestSubmit();
};
el('#next').onclick = () => { historyPages.push(job.position); query(); };
el('#prev').onclick = () => { historyPages.pop(); query(); };
el('#cancel').onclick = async () => {
  if (local) return scan.cancel.abort();
  const current = generation;
  try {
    const response = await fetch('cancel/' + job.id, {method: 'POST'});
    if (!response.ok) throw Error();
  } catch {
    if (current === generation && busy) text('#status', 'Could not cancel');
  }
};
el('#quit').onclick = async () => {
  if (closing) return;
  closing = true;
  scan?.cancel.abort();
  generation++;
  el('#quit').disabled = true;
  try {
    const response = await fetch('close', {method: 'POST'});
    if (!response.ok) throw Error();
    clearInterval(heartbeat);
    text('main', 'Session closed. You may close this tab.');
  } catch {
    closing = false;
    el('#quit').disabled = false;
    busy = false;
    buttons();
    text('#status', 'Could not close. Retry.');
  }
};
query(true);
