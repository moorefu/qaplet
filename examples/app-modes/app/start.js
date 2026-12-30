// SPDX-License-Identifier: MIT
const get = id => document.getElementById(id);
const tide = document.body.classList.contains('Tide');
const duration = tide ? 60 : 1200;
let end = 0, remaining = duration * 1000;
function draw() {
  if (end) remaining = Math.max(0, end - performance.now());
  const seconds = Math.ceil(remaining / 1000);
  const pad = value => String(value).padStart(2, '0');
  get('time').value = pad(Math.floor(seconds / 60)) + ':' + pad(seconds % 60);
  if (!seconds) end = 0;
  get('state').textContent = !seconds ? 'Complete' : !end ? (seconds === duration ? 'Ready' : 'Paused')
    : !tide ? 'Focus' : (duration - seconds) % 10 < 4 ? 'Inhale' : 'Exhale';
  get('face').style.setProperty('--sweep', (100 - 100 * seconds / duration) + '%');
  get('toggle').textContent = end ? 'Pause' : remaining && remaining < duration * 1000 ? 'Resume' : 'Start';
}
get('toggle').onclick = () => {
  if (!remaining) remaining = duration * 1000;
  end = end ? 0 : performance.now() + remaining;
  draw();
};
get('reset').onclick = () => {end = 0; remaining = duration * 1000; draw();};
get('close').onclick = async () => {
  try {
    if (!(await fetch('close', {method:'POST'})).ok) throw Error();
  } catch { get('connection').textContent = 'Disconnected'; }
};
async function heartbeat() {
  let live = false;
  try { live = (await fetch('__qaplet/heartbeat', {method:'POST'})).ok; } catch {}
  get('connection').textContent = live ? 'Live' : 'Disconnected';
}
draw();
setInterval(draw, 200);
heartbeat();
setInterval(heartbeat, 30000);
