// SPDX-License-Identifier: MIT
// One process per sample. Elapsed ms includes any GC during the workload.
import { Buffer } from 'node:buffer';
import { performance } from 'node:perf_hooks';

const times = {};
function measure(name, fn, expected) {
    const start = performance.now();
    const result = fn();
    times[name] = performance.now() - start;
    if (result !== expected) throw Error(name + ' checksum ' + result);
}

measure('arithmetic', () => {
    let sum = 0;
    for (let i = 0; i < 1000000; i++) sum += i;
    return sum;
}, 499999500000);

measure('objects', () => {
    let value = 0;
    for (let i = 0; i < 100; i++) {
        const batch = [];
        for (let j = 0; j < 1000; j++) batch.push({i, j});
        value += batch[999].j;
    }
    return value;
}, 99900);

measure('collections', () => {
    const map = new Map(), set = new Set();
    for (let i = 0; i < 30000; i++) {
        map.set(i, i + 1);
        set.add(i);
    }
    let sum = 0;
    for (const key of set) {
        sum += map.get(key);
        if (!map.delete(key) || !set.delete(key)) throw Error('delete');
    }
    return sum;
}, 450015000);

measure('bufferTypedArray', () => {
    let sum = 0;
    for (let i = 0; i < 2000; i++) {
        const buf = Buffer.alloc(1024);
        buf[99] = 27;
        sum += new Uint8Array(buf.buffer, buf.byteOffset, buf.length)[99];
    }
    return sum;
}, 54000);

const start = performance.now();
for (let i = 0; i < 1000; i++) await new Promise(resolve => setImmediate(resolve));
times.immediates1000 = performance.now() - start;
const timers = performance.now();
for (let i = 0; i < 12; i++) await new Promise(resolve => setTimeout(resolve, 1));
times.timers12 = performance.now() - timers;
console.log(JSON.stringify(times));
