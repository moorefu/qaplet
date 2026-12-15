// SPDX-License-Identifier: MIT
(() => {
    function check(condition, message) {
        if (!condition) throw Error(message);
    }
    const weak = new WeakMap(), set = new WeakSet();
    const key = {};
    weak.set(key, 7);
    set.add(key);
    for (let i = 0; i < 5000; i++) {
        const tmp = {};
        weak.set(tmp, i);
        set.add(tmp);
    }
    if (typeof collectForTest === 'function') collectForTest();
    check(weak.get(key) === 7 && set.has(key), 'live weak key');
    check(weak.delete(key) && set.delete(key), 'weak removal');

    let closed = 0;
    const marker = {};
    function* first() { try { yield 1; } finally { closed++; } }
    function* failing() { throw marker; }
    try {
        Iterator.zip([first(), failing()]).next();
        throw Error('zip accepted throw');
    } catch (e) { check(e === marker && closed === 1, 'zip cleanup'); }
    const array = [0, 2];
    const cursor = array.values();
    Object.defineProperty(array, '0', {get() { return cursor.next().value + 1; }});
    check(cursor.next().value === 3 && cursor.next().done, 'reentrant cursor');
    const source = [1, 2, 3];
    const proxy = new Proxy(source, {get(target, name) {
        if (name === '0') target.length = 1;
        return Reflect.get(target, name);
    }});
    check([...proxy].join() === '1', 'proxy truncation');
    // A throwing next() propagates directly. A throwing consumer closes the iterator.
    let returned = 0;
    const throwing = {
        [Symbol.iterator]() { return this; },
        next() { throw marker; },
        return() { returned++; return {}; },
    };
    try { [...throwing]; throw Error('spread accepted throw'); }
    catch (e) { check(e === marker, 'spread exception'); }
    check(returned === 0, 'throwing next must not call return');
    try { Array.from(first(), () => { throw marker; }); }
    catch (e) { check(e === marker, 'consumer exception'); }
    check(closed === 2, 'IteratorClose');
    const buf = new ArrayBuffer(16, {maxByteLength: 64});
    const tracking = new Uint8Array(buf, 4);
    const fixed = new Uint8Array(buf, 4, 4);
    buf.resize(3);
    check(!tracking.length && !fixed.length, 'out of bounds');
    buf.resize(12);
    check(tracking.length === 8 && fixed.length === 4, 'resize recovery');
    const frozen = buf.transferToImmutable();
    check(!tracking.length && !fixed.length && frozen.immutable, 'transfer');
    check(!Reflect.set(new Uint8Array(frozen), '0', 42), 'immutable write');
    return 42;
})()
