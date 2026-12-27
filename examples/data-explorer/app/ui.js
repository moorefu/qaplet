// SPDX-License-Identifier: MIT
const el = selector => document.querySelector(selector);
const text = (selector, value) => { el(selector).textContent = value; };
const count = number => number.toLocaleString('en-US');
const size = n => n >= 1048576 ? +(n / 1048576).toFixed(2) + ' MiB' : +(n / 1024).toFixed(1) + ' KiB';
const delay = ms => new Promise(resolve => setTimeout(resolve, ms));
const heartbeat = setInterval(() => fetch('__qaplet/heartbeat', {method: 'POST'}).catch(() => {}), 15000);
let generation = 0, job, busy = false, closing = false, historyPages = [0], filter = '';

function buttons() {
  const ready = job?.state === 'ready';
  el('#prev').disabled = busy || historyPages.length < 2;
  el('#next').disabled = busy || !ready || job.position >= job.size;
  el('#apply').disabled = el('#term').disabled = busy;
  el('#reset').disabled = busy;
  el('#cancel').hidden = !busy;
  el('#cancel').disabled = !job || job.state !== 'reading';
  const link = el('#export');
  if (ready && job.rows.length && !busy) {
    link.href = 'export/' + job.id;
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

function table(lines) {
  if (!lines.length) return message('No matching rows. Clear the filter to view all records.');
  const rows = lines.map(line => JSON.parse(line));
  const names = [...new Set(rows.flatMap(Object.keys))].slice(0, 16);
  el('#message').hidden = true;
  const header = el('thead').insertRow();
  for (const name of names) {
    const cell = document.createElement('th');
    cell.scope = 'col';
    cell.textContent = name;
    header.append(cell);
  }
  for (const item of rows) {
    const row = el('tbody').insertRow();
    for (const name of names) {
      const cell = row.insertCell();
      const value = Object.hasOwn(item, name) ? item[name] : null;
      const label = value == null ? '—' : typeof value === 'object' ? JSON.stringify(value) : String(value);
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
  text('#size', size(job.size));
  text('#storage', job.storage + ' · STORE');
  text('#verified', size(job.usage.loaded));
  text('#backend', job.backend + ' · ' + count(job.usage.reads) + ' reads');
  text('#cache', size(job.usage.cachedBytes) + ' / ' + size(job.usage.cacheBudget));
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

async function query() {
  if (busy || closing) return;
  const current = ++generation;
  busy = true;
  job = undefined;
  buttons();
  message('Reading verified windows…');
  try {
    const body = JSON.stringify({filter, start: historyPages.at(-1)});
    let response = await fetch('search', {method: 'POST', body});
    while (current === generation) {
      if (!response.ok) throw Error('Search request failed.');
      const data = await response.json();
      if (current !== generation) return;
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

el('#search').onsubmit = event => {
  event.preventDefault();
  if (busy || closing) return;
  filter = el('#term').value.trim();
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
query();
