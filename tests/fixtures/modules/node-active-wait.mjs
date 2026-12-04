/* SPDX-License-Identifier: MIT */
import { mark } from 'host:node-active-wait';
import { onEvent } from 'qaplet:events';

await new Promise(resolve => onEvent(resolve));
mark();
await new Promise(() => {});
