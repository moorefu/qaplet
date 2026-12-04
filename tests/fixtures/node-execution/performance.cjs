/* SPDX-License-Identifier: MIT */
const hooks = require('node:perf_hooks');
if (globalThis.performance !== hooks.performance) throw new Error('performance identity');
if (typeof performance.now !== 'function') throw new Error('performance.now missing');
const now = performance.now;
for (const receiver of [undefined, null, {}, Object.create(performance)]) {
  let caught;
  try { now.call(receiver); } catch (error) { caught = error; }
  if (!(caught instanceof TypeError) || caught.code !== 'ERR_INVALID_THIS') throw new Error('performance receiver error');
}
const first = performance.now();
if (!Number.isFinite(first) || first < 0) throw new Error('invalid initial performance time');
let last = first;
for (let i = 0; i < 1000; ++i) {
  const next = performance.now();
  if (!Number.isFinite(next) || next < last) throw new Error('performance moved backwards');
  last = next;
}
process.exitCode = 1;
queueMicrotask(() => {
  if (performance.now() < last) throw new Error('clock reset at checkpoint');
  if (require('perf_hooks').performance !== performance) throw new Error('bare identity');
  process.exitCode = 0;
});
