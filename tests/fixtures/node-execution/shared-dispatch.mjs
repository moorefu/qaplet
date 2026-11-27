/* SPDX-License-Identifier: MIT */
import { onEvent } from 'qaplet:events';
import { mark } from 'host:execution';

onEvent(() => {
  mark();
  let ticks = 0;
  let jobs = 0;
  function job() {
    ++jobs;
    if (jobs === 1 || jobs === 49999 || jobs === 50000) mark();
    if (jobs < 50000) Promise.resolve().then(job);
  }
  function tick() {
    if (++ticks < 50000) {
      process.nextTick(tick);
    } else {
      mark();
      Promise.resolve().then(job);
    }
  }
  process.nextTick(tick);
});
await new Promise(() => {});
