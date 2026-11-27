/* SPDX-License-Identifier: MIT */
import { onEvent } from 'qaplet:events';
import { delay, mark } from 'host:execution';
onEvent(() => {
  process.nextTick(delay);
  process.nextTick(() => {
    delay();
    mark();
  });
});
