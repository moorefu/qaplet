/* SPDX-License-Identifier: MIT */
import { delay, mark } from 'host:execution';
process.nextTick(() => {
  delay();
  process.nextTick(() => {
    delay();
    mark();
  });
});
