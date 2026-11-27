/* SPDX-License-Identifier: MIT */
import { onEvent } from 'qaplet:events';
import { performance } from 'node:perf_hooks';
const before = performance.now();
if (!Number.isFinite(before) || before < 600) {
  throw new Error('first performance sample excluded pre-entry Host dwell');
}
await new Promise(resolve => onEvent(resolve));
const after = performance.now();
if (!Number.isFinite(after) || after - before <= 30000) {
  throw new Error('performance clock excluded real Host dwell');
}
