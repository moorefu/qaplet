/* SPDX-License-Identifier: MIT */
import { performance } from 'node:perf_hooks';
import { armClock, mark } from 'host:execution';

const receiver = new Proxy(performance, {
  getOwnPropertyDescriptor(target, key) {
    mark();
    armClock();
    return Reflect.getOwnPropertyDescriptor(target, key);
  }
});
try {
  const elapsed = performance.now.call(receiver);
  if (Number.isFinite(elapsed) && elapsed >= 0) mark();
} catch {
  // An ordinary JS exception would allow the next Host call.
}
mark();
