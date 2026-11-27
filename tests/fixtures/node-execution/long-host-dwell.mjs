/* SPDX-License-Identifier: MIT */
import { onEvent } from 'qaplet:events';
import { performance } from 'node:perf_hooks';
const before = performance.now();
await new Promise(resolve => onEvent(resolve));
if (performance.now() - before <= 30000) {
  throw new Error('performance clock excluded real Host dwell');
}
