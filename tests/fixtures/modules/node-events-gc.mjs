import EventEmitter from 'node:events';
import {check} from 'host:ee';
check(0);
if (Object.prototype.toString.call(new EventEmitter()) !== '[object Object]') throw new Error('emitter object brand');
for (let i = 0; i < 6000; ++i) {
  const e = new EventEmitter();
  e.on('cycle', () => e);
  if (i === 0) check(1);
  const pressure = new Array(10000).fill(i);
  if (pressure[9999] !== i) throw new Error('pressure result');
}
const retained = new EventEmitter();
retained.on('one', () => 1).on('two', () => 2);
globalThis.retainedEmitter = retained;
