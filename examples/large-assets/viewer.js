// SPDX-License-Identifier: MIT
const el = id => document.querySelector(id);
const canvas = el('canvas');
const slider = el('input');
const statusText = el('#status');
const heartbeat = setInterval(() => fetch('__qaplet/heartbeat', {method: 'POST'}).catch(() => {}), 15000);
const hex = value => '0x' + value.toString(16).padStart(8, '0').toUpperCase();
const fmt = value => value.toLocaleString('en-US');
let info, current, bytes;
let closing = false, generation = 0;

function draw() {
  if (closing || !bytes) return;
  canvas.width = Number(el('#stride').value);
  canvas.height = Math.ceil(bytes.length / canvas.width);
  const context = canvas.getContext('2d');
  const image = context.createImageData(canvas.width, canvas.height);
  const stops = [[28,13,61], [62,59,146], [16,144,158], [102,204,151], [253,229,95]];
  for (let i = 0; i < bytes.length; ++i) {
    const step = bytes[i] / 64;
    const j = Math.floor(step);
    for (let k = 0; k < 3; ++k)
      image.data[i*4+k] = stops[j][k] + (step-j) * (stops[j+1][k]-stops[j][k]);
    image.data[i*4+3] = 255;
  }
  context.putImageData(image, 0, 0);
  el('#sample').textContent = 'Move over the image to inspect a byte.';
}
el('#stride').onchange = draw;
canvas.onpointermove = event => {
  if (closing || !bytes) return;
  const x = Math.floor(event.offsetX * canvas.width / canvas.clientWidth);
  const y = Math.floor(event.offsetY * canvas.height / canvas.clientHeight);
  const i = y * canvas.width + x;
  el('#sample').textContent = i >= bytes.length ? 'Padding' : hex(current * info.pageBytes + i) + '  =  ' + bytes[i];
};
async function show(page) {
  if (closing) return;
  const request = generation;
  slider.disabled = el('#back').disabled = el('#next').disabled = true;
  statusText.className = '';
  statusText.textContent = 'Reading…';
  try {
    const response = await fetch('page/' + page);
    if (request !== generation) return;
    if (!response.ok) throw Error();
    const data = new Uint8Array(await response.arrayBuffer());
    if (request !== generation) return;
    const start = page * info.pageBytes;
    if (data.length !== Math.min(info.pageBytes, info.size - start)) throw Error();
    bytes = data;
    current = page;
    draw();
    el('#number').textContent = 'Page ' + fmt(page + 1) + ' of ' + fmt(info.pages);
    el('#region').textContent = hex(start) + ' – ' + hex(start + bytes.length - 1);
    statusText.textContent = 'Verified window · ' + fmt(bytes.length) + ' bytes';
  } catch {
    if (request !== generation) return;
    statusText.className = 'error';
    statusText.textContent = 'Could not verify this page. Check the data file.';
  } finally {
    if (request === generation) {
      slider.disabled = false;
      slider.value = current ?? 0;
      el('#back').disabled = !current;
      el('#next').disabled = current === undefined || current + 1 === info.pages;
    }
  }
}
el('#next').onclick = () => show(current + 1);
el('#back').onclick = () => show(current - 1);
slider.onchange = () => show(Number(slider.value));
async function start() {
  const request = generation;
  try {
    const response = await fetch('info');
    if (request !== generation) return;
    if (!response.ok) throw Error();
    const data = await response.json();
    if (request !== generation) return;
    info = data;
    slider.max = data.pages - 1;
    el('#summary').textContent = fmt(data.size) + ' bytes · ' + fmt(data.pageBytes / 1024) + ' KiB per page';
    el('#storage').textContent = (data.external ? 'assets.qap' : 'Embedded') + ' · STORE · ' + data.backend;
    await show(0);
  } catch {
    if (request === generation) statusText.textContent = 'Resource unavailable.';
  }
}

const quit = el('#quit');
quit.onclick = async () => {
  if (closing) return;
  closing = quit.disabled = true;
  // Invalidate outstanding requests even if the close request itself fails.
  generation++;
  try {
    const response = await fetch('close', {method: 'POST'});
    if (!response.ok) throw Error();
    clearInterval(heartbeat);
    document.querySelector('main').textContent = 'Closed. You may close this tab.';
  } catch {
    closing = quit.disabled = false;
    if (info) await show(current ?? 0);
    else await start();
    if (!closing) statusText.textContent = 'Could not close this session.';
  }
};
start();
