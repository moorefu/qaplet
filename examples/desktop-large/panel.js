// SPDX-License-Identifier: MIT
const find = selector => document.querySelector(selector);
const source = find('#rows').content.textContent;
const rows = JSON.parse(source);
const slider = find('input');
const ctx = find('canvas').getContext('2d');
ctx.fillStyle = '#007e71';
rows.forEach(({temperature10}, index) => {
  ctx.fillRect(1596 * index / rows.length, 325 - (temperature10 - 120) * 2.65, 3, 3);
});

function display() {
  const row = rows[slider.value];
  const day = row.second < 86400 ? '1' : '2';
  find('#time').textContent = day + ' / ' + new Date(row.second * 1000).toISOString().slice(11, 19);
  find('#air').textContent = (row.temperature10 / 10).toFixed(1) + ' °C';
  find('#humidity').textContent = row.humidity + '%';
  find('#wind').textContent = (row.wind10 / 10).toFixed(1) + ' m/s';
}
slider.oninput = display;
display();

const statusLine = find('#status');
const check = find('#check');
check.onclick = async () => {
  check.disabled = true;
  statusLine.textContent = 'Comparing page data with the API…';
  try {
    const reply = await fetch('api/samples');
    if (!reply.ok || await reply.text() !== source) throw Error();
    statusLine.textContent = 'API matches all ' + rows.length.toLocaleString() + ' readings.';
  } catch {
    statusLine.textContent = 'Could not verify all readings. Try again.';
  } finally { check.disabled = false; }
};
check.click();
const timer = setInterval(() => fetch('__qaplet/heartbeat', {method: 'POST'}).catch(() => {}), 15000);
find('#close').onclick = async () => {
  try {
    if (!(await fetch('close', {method: 'POST'})).ok) throw Error();
    clearInterval(timer);
    statusLine.textContent = 'Closed. You can close this window.';
  } catch { statusLine.textContent = 'Could not close the service.'; }
};
