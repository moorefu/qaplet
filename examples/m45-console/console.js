// SPDX-License-Identifier: MIT
'use strict';
const find = selector => document.querySelector(selector);
const show = (selector, value) => { find(selector).textContent = value; };
const mib = bytes => Number(bytes) / 1048576;
const form = find('form');
const samples = [];
let stopped = false;

function draw() {
  const canvas = find('canvas');
  const width = canvas.clientWidth, height = canvas.clientHeight;
  canvas.width = width * devicePixelRatio;
  canvas.height = height * devicePixelRatio;
  const ctx = canvas.getContext('2d');
  ctx.scale(devicePixelRatio, devicePixelRatio);
  const max = Math.ceil(Math.max(...samples, 1) * 1.1);
  ctx.strokeStyle = '#293c40';
  ctx.fillStyle = '#a1b4b9';
  ctx.font = '12px monospace';
  for (let i = 0; i <= 4; i++) {
    const y = 10 + i * (height - 20) / 4;
    ctx.fillText(String(max * (4 - i) / 4), 0, y + 4);
    ctx.beginPath();
    ctx.moveTo(52, y);
    ctx.lineTo(width, y);
    ctx.stroke();
  }
  let x, y;
  ctx.beginPath();
  samples.forEach((value, i) => {
    x = 52 + i * (width - 56) / 59;
    y = height - 10 - value / max * (height - 20);
    ctx.lineTo(x, y);
  });
  if (!samples.length) return;
  ctx.strokeStyle = '#8df6ca';
  ctx.lineWidth = 2;
  ctx.stroke();
  ctx.lineTo(x, height - 10);
  ctx.lineTo(52, height - 10);
  ctx.fillStyle = '#8df6ca16';
  ctx.fill();
  ctx.beginPath();
  ctx.arc(x, y, 3, 0, Math.PI * 2);
  ctx.fillStyle = '#8df6ca';
  ctx.fill();
}
addEventListener('resize', draw);

const events = new EventSource('/events');
function statusLabel(value) {
  show('#status', value);
  find('#status').classList.toggle('live', value === 'Live');
}
events.onmessage = event => {
  const {usage, platform, arch, settings, uptimeMs} = JSON.parse(event.data);
  statusLabel('Live');
  show('#name', settings.name);
  show('#host', location.host + ' · ' + platform + ' / ' + arch + ' · up ' + Math.floor(uptimeMs / 1000) + ' s');
  show('#engine', mib(usage.engineBytes).toFixed(2) + ' MiB');
  show('#native', mib(usage.nativeBytes).toFixed(2) + ' MiB');
  show('#queue', usage.queueDepth);
  show('#sockets', usage.networkSockets);
  samples.push(mib(usage.engineBytes));
  if (samples.length > 60) samples.shift();
  show('#window', samples.length + ' / 60 samples · every ' + settings.interval + ' s');
  draw();
  const list = find('#details');
  list.replaceChildren();
  for (const [key, count] of Object.entries(usage)) {
    const label = document.createElement('dt'), value = document.createElement('dd');
    label.textContent = key;
    value.textContent = count;
    list.append(label, value);
  }
};
events.onerror = () => { if (!stopped) statusLabel('Reconnecting'); };
function markStopped() {
  stopped = true;
  events.close();
  statusLabel('Server stopped');
  for (const control of document.querySelectorAll('button, input, select')) control.disabled = true;
}
events.addEventListener('closed', markStopped);

async function request(path, options) {
  const response = await fetch(path, {redirect: 'error', ...options});
  const data = await response.json();
  if (!response.ok) throw Error(data.error);
  return data;
}
request('/config').then(settings => {
  form.elements.label.value = settings.name;
  form.elements.interval.value = settings.interval;
  find('#save').disabled = stopped;
}).catch(() => show('#message', 'Could not load settings. Reload to retry.'));

form.onsubmit = async event => {
  event.preventDefault();
  find('#save').disabled = true;
  try {
    await request('/config', {
      method: 'PUT', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({name: form.elements.label.value.trim(), interval: Number(form.elements.interval.value)})
    });
    show('#message', 'Saved to settings.json');
  } catch (error) {
    show('#message', error.message);
  } finally {
    find('#save').disabled = stopped;
  }
};

find('#download').onclick = async () => {
  find('#download').disabled = true;
  const progress = find('progress');
  progress.value = 0;
  show('#transfer', 'Starting…');
  try {
    const response = await fetch('/sample.csv', {redirect: 'error'});
    const total = Number(response.headers.get('x-sample-bytes'));
    if (!response.ok || !(total > 0 && total <= 65536)) throw Error();
    const reader = response.body.getReader();
    const chunks = [];
    let received = 0;
    for (;;) {
      const {value, done} = await reader.read();
      if (done) break;
      received += value.length;
      if (received > total) {
        await reader.cancel();
        throw Error();
      }
      chunks.push(value);
      progress.value = received / total;
      show('#transfer', received + ' / ' + total + ' bytes');
    }
    if (received !== total) throw Error();
    const link = document.createElement('a');
    link.href = URL.createObjectURL(new Blob(chunks, {type: 'text/csv'}));
    link.download = 'sample.csv';
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 30000);
    show('#transfer', 'Received ' + total + ' bytes');
  } catch {
    show('#transfer', 'Transfer failed. Try again.');
  } finally {
    find('#download').disabled = stopped;
  }
};
find('#stop').onclick = async () => {
  if (!confirm('Stop this server for all local tabs?')) return;
  try {
    await request('/shutdown', {method: 'POST'});
    markStopped();
  } catch {
    if (!stopped) statusLabel('Stop failed');
  }
};
