// SPDX-License-Identifier: MIT
import {sample} from 'host:isolation';

const tag = sample();
let live = Buffer.alloc(tag * 1024 * 1024, tag);
let cycle = {data: Buffer.alloc(65536)};
cycle.self = cycle;
sample();
cycle = null;
await Promise.resolve();
sample();

if (live.some(byte => byte !== tag)) throw Error('cross-runtime data');
live = null;
if (tag === 1) await import('../../../tests/fixtures/node-buffer/heap.mjs');
