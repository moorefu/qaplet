// SPDX-License-Identifier: MIT
import {resourceUsage} from 'qaplet:runtime';
const first = resourceUsage();
const used = first.engineBytes;
const hold = Array.from({length: 512}, (_, i) => ({i}));
const next = resourceUsage();
for (const stats of [first, next]) {
  if (Object.getPrototypeOf(stats) !== null || !Object.isFrozen(stats)) throw Error('Mutable snapshot');
  for (const key of ['engineBytes','enginePeakBytes','nativeBytes','nativePeakBytes',
                     'modules','sourceCacheBytes','queueDepth','queuePeak']) {
    if (typeof stats[key] !== 'bigint' || stats[key] < 0n) throw Error(key);
  }
  if (stats.nativePeakBytes < stats.nativeBytes || stats.enginePeakBytes < stats.engineBytes ||
      stats.queuePeak < stats.queueDepth) throw Error('Inconsistent peak');
}
if (first === next || first.engineBytes !== used || hold[511].i !== 511 ||
    next.engineBytes <= used || next.enginePeakBytes < first.enginePeakBytes) throw Error('Stale snapshot');
if (typeof console !== 'undefined') console.log('resourceUsage ok');
