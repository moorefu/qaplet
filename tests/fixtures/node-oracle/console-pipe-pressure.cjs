'use strict';

const {stdout} = require('node:process');
const trace = [];
const write = stdout.write;
const payload = 'a'.repeat(131072);
let wrote = false;

stdout.write = function (chunk, encoding, callback) {
  if (wrote || chunk !== payload + '\n') throw new Error('Expected one formatted write');
  wrote = true;
  const cb = typeof encoding === 'function' ? encoding : callback;
  if (typeof cb !== 'function') throw new Error('Missing console write callback');
  const ready = write.call(this, chunk, error => {
    if (error) throw error;
    trace.push('callback');
    cb(null);
  });
  trace.push(ready ? 'ready' : 'backpressure');
  return ready;
};
stdout.on('drain', () => trace.push('drain'));
const detached = console.debug;
if (detached('%s', payload) !== undefined) throw new Error('Global method return value');
trace.push('return');
process.once('beforeExit', () => {
  if (!wrote) throw new Error('Missing formatted write');
  console.error(JSON.stringify(trace));
});
