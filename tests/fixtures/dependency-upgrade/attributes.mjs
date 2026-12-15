// SPDX-License-Identifier: MIT
// Run as an entry point in both the standard and Node modes.
const node = typeof process !== 'undefined';
const ordinary = await import('./ordinary.mjs');
if (ordinary.default !== 42) throw Error('ordinary import');
for (const type of ['text', 'bytes', 'json']) {
    let rejected = false;
    try {
        await import('./ordinary.mjs', { with: { type } });
    } catch (error) {
        const expected = type === 'json' ? 'ERR_IMPORT_ATTRIBUTE_TYPE_INCOMPATIBLE'
                                         : 'ERR_IMPORT_ATTRIBUTE_UNSUPPORTED';
        if (node && error.code !== expected) throw error;
        rejected = true;
    }
    if (!rejected || await import('./ordinary.mjs') !== ordinary) throw Error(type);
}
if (typeof Intl !== 'undefined' || typeof Temporal !== 'undefined'
    || typeof Iterator.zip !== 'function' || typeof ArrayBuffer.prototype.transferToImmutable !== 'function')
    throw Error('unexpected engine features');
const a = new Int32Array(new SharedArrayBuffer(4));
const mismatch = Atomics.waitAsync(a, 0, 1);
const immediate = Atomics.waitAsync(a, 0, 0, 0);
if (mismatch.async || mismatch.value !== 'not-equal'
    || immediate.async || immediate.value !== 'timed-out') throw Error('waitAsync immediate');
const pending = Atomics.waitAsync(a, 0, 0);
if (!pending.async || Atomics.notify(a, 0) !== 1 || await pending.value !== 'ok')
    throw Error('same-runtime notify');
