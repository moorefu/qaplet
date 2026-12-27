// SPDX-License-Identifier: MIT
// Browser-independent checks on the real UI module. Only DOM and HTTP are stubbed.
const elements = new Map();
function element(key) {
  if (!elements.has(key)) elements.set(key, {
    value: '', replaceChildren() {}, setAttribute() {}, removeAttribute() {}
  });
  return elements.get(key);
}
globalThis.document = {querySelector: element};
globalThis.history = {
  state: {starts: [0, 2, 5]},
  replaceState(value) { this.state = {starts: [...value.starts]}; }
};
const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
async function until(test, message) {
  for (let i = 0; i < 100; ++i) {
    if (test()) return;
    await wait(10);
  }
  throw Error(message);
}
const current = {
  id: 77, start: 5, position: 12, size: 99, filter: ' live ', rows: [],
  usage: {loaded: 1, reads: 1, cachedBytes: 1, cacheBudget: 1024}, state: 'reading',
  memory: {engine: 10, native: 4}, storage: 'Embedded', format: 'JSONL', backend: 'pread'
};
let submitted, conflict = false;
globalThis.fetch = async (path, options) => {
  if (path === 'search') {
    if (current.state === 'reading') {
      conflict = true;
      return {status: 409, ok: false};
    }
    submitted = JSON.parse(options.body);
    current.state = 'ready';
  } else if (path === 'cancel/77') current.state = 'cancelled';
  else if (path !== 'status' && path !== 'close') throw Error('Wrong request ' + path);
  return {ok: true, status: 200, json: async () => ({...current})};
};
await import('./ui.mjs');
const failures = [];
try {
  await until(() => !element('#cancel').disabled || !element('#apply').disabled, 'Refresh hung');
  if (element('#cancel').disabled || element('#term').value !== current.filter)
    failures.push('Refresh lost the active job');
  else await element('#cancel').onclick();
  if (current.state === 'reading') current.state = 'cancelled';
  await until(() => !element('#apply').disabled, 'Cancel did not settle');
  if (element('#page').textContent !== 'Page 3') failures.push('Lost page number');
  element('#prev').onclick();
  await until(() => !element('#apply').disabled, 'Previous did not settle');
  if (submitted?.start !== 2 || submitted.filter !== current.filter || element('#page').textContent !== 'Page 2')
    failures.push('Previous skipped the second page');
  if (globalThis.history.state.starts.join(',') !== '0,2') failures.push('Wrong saved offsets');
  current.state = 'reading';
  element('#next').onclick();
  await until(() => conflict && !element('#cancel').disabled, 'Conflict recovery hung');
  await element('#cancel').onclick();
  await until(() => !element('#apply').disabled, 'Second cancel did not settle');
  for (const filter of [' a ', '   ']) {
    element('#term').value = filter;
    element('#search').onsubmit({preventDefault() {}});
    await until(() => !element('#apply').disabled, 'Search did not settle');
    if (submitted?.filter !== filter || submitted.start !== 0)
      failures.push('Literal filter changed ' + JSON.stringify(filter));
  }
} finally {
  await element('#quit').onclick();
}
if (failures.length) throw Error(failures.join(' / '));
console.log('Reload, cancellation, retry and literal filters ok');
