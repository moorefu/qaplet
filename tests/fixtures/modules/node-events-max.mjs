import EventEmitter from 'node:events';
function check(v) { if (!v) throw new Error('warning maximum contract'); }
const e = new EventEmitter();
check(e.getMaxListeners() === 10);
for (const value of [0, Infinity, 1.5]) check(e.setMaxListeners(value) === e && e.getMaxListeners() === value);
for (const value of [-1, NaN]) {
  try { e.setMaxListeners(value);throw new Error('invalid max accepted'); }
  catch (error) { check(error instanceof RangeError && error.code === 'ERR_OUT_OF_RANGE'); }
}
const Type = TypeError;
globalThis.TypeError = function() { throw new Error('global constructor invoked'); };
try { e.setMaxListeners('1');throw new Error('invalid type accepted'); }
catch (error) { check(error instanceof Type && error.code === 'ERR_INVALID_ARG_TYPE'); }
globalThis.TypeError = Type;
EventEmitter.defaultMaxListeners = 3;
check(new EventEmitter().getMaxListeners() === 3 && e.getMaxListeners() === 1.5);
EventEmitter.defaultMaxListeners = 10;
const unlimited = new EventEmitter().setMaxListeners(Infinity);
for (let i = 0; i < 12; ++i) unlimited.on('v', () => {});
check(unlimited.listenerCount('v') === 12);
check(new EventEmitter({captureRejections:false}) instanceof EventEmitter);
