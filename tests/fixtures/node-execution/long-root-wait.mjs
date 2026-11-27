/* SPDX-License-Identifier: MIT */
import { performance } from 'node:perf_hooks';
const product = !!process.versions.qaplet;
const { setTimeout } = await import(product ? 'qaplet:timers' : 'node:timers');
const began = performance.now();
await new Promise(resolve => setTimeout(resolve, 31000));
const ended = performance.now();
if (!Number.isFinite(began) || !Number.isFinite(ended) ||
    globalThis.performance !== performance || ended - began <= 30000) {
  throw new Error('performance clock failed to include the actual root wait');
}
