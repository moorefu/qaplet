import EventEmitter from 'node:events';
import {check,mark} from 'host:ee';
function assert(v) { if (!v) throw new Error('listener hard quota'); }
let poisonCalls = 0;
Object.defineProperty(RangeError.prototype,'code',{set() { ++poisonCalls;throw new Error('inherited setter'); },configurable:true});
const a = new EventEmitter().setMaxListeners(0), b = new EventEmitter().setMaxListeners(Infinity);
function fn() {}
check(0);a.on('x', fn).on('x', fn);check(2);
try { a.once('y', fn);throw new Error('object quota bypassed'); }
catch (error) { assert(error instanceof RangeError && error.code === 'ERR_QAPLET_LIMIT' && Object.hasOwn(error,'code')); }
b.on('x', fn);check(3);
try { b.on('y', fn);throw new Error('instance quota bypassed'); }
catch (error) { assert(error instanceof RangeError && error.code === 'ERR_QAPLET_LIMIT'); }
assert(a.listenerCount('x') === 2 && b.listenerCount('x') === 1 && !poisonCalls);
a.off('x', fn);check(2);b.once('once', function() { check(2);b.emit('once'); });check(3);
b.emit('once');check(2);
a.removeAllListeners();b.removeAllListeners();check(0);
const order = [];
a.on('dispatch', () => { a.off('dispatch', tail);b.on('new', fn);check(2); });
function tail() { order.push('snapshot'); }
a.on('dispatch', tail);a.emit('dispatch');
assert(order.join(',') === 'snapshot');check(2);
delete RangeError.prototype.code;
// Native final cleanup releases these records without invoking user hooks.
a.removeAllListeners();b.removeAllListeners();
a.on('removeListener', () => { mark();throw new Error('native shutdown invoked JS'); });
a.on('retained', fn);check(2);
globalThis.retainedEmitter = a;
// Keep the entry pending until the public Host closes the live instance.
await new Promise(() => {});
