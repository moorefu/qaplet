/* SPDX-License-Identifier: MIT */
import { onEvent } from 'qaplet:events';
import { mark } from 'host:execution';

await new Promise(resolve => process.nextTick(() => process.nextTick(resolve)));
onEvent(() => process.nextTick(mark));
