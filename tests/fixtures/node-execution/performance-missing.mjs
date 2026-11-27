/* SPDX-License-Identifier: MIT */
import hooks, * as namespace from 'node:perf_hooks';

if (Object.keys(namespace).sort().join(',') !== 'default,performance' ||
    Object.keys(hooks).join(',') !== 'performance' ||
    namespace.performance !== globalThis.performance) {
  throw new Error('unexpected perf_hooks surface');
}

let missingExport;
try {
  await import('./performance-missing-export.mjs');
} catch (error) {
  missingExport = error;
}
if (!(missingExport instanceof SyntaxError)) {
  throw new Error('missing PerformanceObserver export did not produce SyntaxError');
}

let missingMethod;
try {
  namespace.performance.mark('absent');
} catch (error) {
  missingMethod = error;
}
if ('mark' in namespace.performance || !(missingMethod instanceof TypeError)) {
  throw new Error('absent performance.mark did not produce TypeError');
}
