/* SPDX-License-Identifier: MIT */
import hooks, { performance as imported } from 'node:perf_hooks';
if (globalThis.performance !== imported || hooks.performance !== imported) throw new Error('performance identity');
const initial = imported.now();
if (!Number.isFinite(initial) || initial < 0) throw new Error('invalid initial time');
process.exitCode = 1;
await Promise.resolve();
if (imported.now() < initial) throw new Error('clock reset at checkpoint');
process.exitCode = 0;
