// SPDX-License-Identifier: MIT
// Run with --compat=node in a private, writable fixture directory.
import fs from 'node:fs';
import { Buffer } from 'node:buffer';
function check(condition, label) {
    if (!condition) throw Error(label);
}
const writable = Buffer.alloc(4);
writable[0] = 42;
const bytes = new Uint8Array(writable.buffer.transferToImmutable());
check(writable.length === 0 && bytes[0] === 42, 'detached source');
const descriptor = Object.getOwnPropertyDescriptor(bytes, '0');
check(descriptor.value === 42 && !descriptor.writable, 'immutable element descriptor');
check(!Reflect.set(bytes, '0', 23) && bytes[0] === 42, 'immutable array write');
const fd = fs.openSync('immutable-test.bin', 'wx+');
try {
    check(fs.writeSync(fd, bytes, 0, 1, 0) === 1, 'read-only write source');
    const copy = Buffer.alloc(1);
    check(fs.readSync(fd, copy, 0, 1, 0) === 1 && copy[0] === 42, 'ordinary Buffer');
    let syncError;
    try { fs.readSync(fd, bytes, 1, 1, 0); } catch (error) { syncError = error; }
    check(syncError?.code === 'ERR_INVALID_ARG_VALUE', 'sync immutable read destination');
    const asyncError = await new Promise(resolve => {
        try { fs.read(fd, bytes, 1, 1, 0, resolve); } catch (error) { resolve(error); }
    });
    check(asyncError?.code === 'ERR_INVALID_ARG_VALUE', 'async immutable read destination');
    check(bytes[1] === 0, 'native copy must not mutate storage');
} finally {
    fs.closeSync(fd);
    fs.unlinkSync('immutable-test.bin');
}
console.log('immutable file I/O passed');
