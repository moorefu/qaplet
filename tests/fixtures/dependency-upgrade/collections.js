// SPDX-License-Identifier: MIT
// bellard/quickjs#638. A one-element queue crosses compaction repeatedly.
(() => {
    const queue = new Set([0]);
    let count = 0;
    for (const value of queue) {
        queue.delete(value);
        count++;
        if (value < 99) queue.add(value + 1);
    }
    if (count !== 100) throw Error('Set iteration stopped at ' + count);
    for (const collection of [new Map(), new Set()]) {
        const insert = k => collection instanceof Map ? collection.set(k, k) : collection.add(k);
        for (let i = 0; i < 100; i++) insert(i);
        const slow = collection.keys(), fast = collection.keys();
        if (slow.next().value !== 0) throw Error('initial position');
        for (let i = 0; i < 90; i++) {
            if (fast.next().value !== i) throw Error('compaction');
            collection.delete(i);
        }
        insert(91);
        insert(0);
        if (slow.next().value !== 90 || fast.next().value !== 90) throw Error('cursor');
        if ([...slow].join() !== '91,92,93,94,95,96,97,98,99,0') throw Error('order');
        collection.clear();
        insert(42);
        if (fast.next().value !== 42 || !fast.next().done || !slow.next().done) throw Error('clear');
    }
    return count;
})()
