// SPDX-License-Identifier: MIT
// Run under tests/native/engine_upgrade.c with a fresh, bounded runtime.
(() => {
    const map = new WeakMap(), set = new WeakSet();
    const live = [{}, Symbol('live')];
    function check(condition, message) {
        if (!condition) throw Error(message);
    }
    for (const key of live) {
        map.set(key, key);
        set.add(key);
    }

    const finalized = [];
    const registry = new FinalizationRegistry(value => finalized.push(value));
    function temporaryCycle() {
        const key = {};
        key.self = key;
        registry.register(key, 'dropped');
        map.set(key, 7);
        set.add(key);
        return new WeakRef(key);
    }
    const dropped = temporaryCycle();
    const kept = new WeakRef(live[0]);
    registry.register(live[0], 'kept');

    // No explicit delete in the loop. It would compact even on the old engine.
    for (let batch = 0; batch < 200; ++batch) {
        for (let i = 0; i < 1000; ++i) {
            const key = {};
            map.set(key, i);
            set.add(key);
        }
        collectForTest();
        for (const key of live)
            check(map.get(key) === key && set.has(key), 'lost weak key');
    }
    check(dropped.deref() === undefined && kept.deref() === live[0], 'WeakRef');
    for (const key of live) {
        check(map.delete(key) && set.delete(key), 'delete');
        check(!map.delete(key) && !set.delete(key), 'double delete');
        set.add(key);
        const value = map.getOrInsertComputed(key, k => {
            map.set(k, 1);
            for (let i = 0; i < 3000; ++i) map.set({}, i);
            collectForTest();
            return 42;
        });
        check(value === 42 && map.get(key) === 42 && set.has(key), 'reentrant insert');
    }
    for (const [method, receiver] of [[Map.prototype.keys, map], [Set.prototype.keys, set]]) {
        try {
            method.call(receiver);
            throw Error('weak iterator');
        } catch (e) {
            check(e instanceof TypeError, 'borrowed iterator');
        }
    }
    globalThis.survivors = {registry, finalized, map, set, live};
    return 42;
})()
