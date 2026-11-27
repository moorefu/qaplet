/* SPDX-License-Identifier: MIT */
import { performance } from 'node:perf_hooks';
const product = !!process.versions.qaplet;
const { setTimeout } = await import(product ? 'qaplet:timers' : 'node:timers');
const began = performance.now();
await new Promise(resolve => setTimeout(resolve, 31000));
const elapsed = performance.now() - began;
if (globalThis.performance !== performance || elapsed <= 30000) {
  throw new Error('performance clock failed to include the actual root wait');
}
