/* SPDX-License-Identifier: MIT */
import { onEvent } from 'qaplet:events';
import { delay, mark } from 'host:execution';
onEvent(() => {
  delay();
  process.nextTick(mark);
});
