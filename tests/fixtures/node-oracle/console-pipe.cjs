'use strict';

const {stdout} = require('node:process');
const mode = process.argv.at(-1);
const trace = [];
const write = stdout.write;
let wrote = false;
const broken = mode !== 'pressure';
function errorFields(error) {
  if (!(error instanceof Error) || error.code !== 'EPIPE' ||
      !Number.isInteger(error.errno) || error.syscall !== 'write')
    throw new Error('Expected native write EPIPE');
  return [error.code, error.errno, error.syscall].join(':');
}
stdout.write = function (chunk, encoding, callback) {
  if (wrote || typeof chunk !== 'string' || chunk.length !== 131073 || chunk.at(-1) !== '\n')
    throw new Error('Expected a single formatted write');
  wrote = true;
  const cb = typeof encoding === 'function' ? encoding : callback;
  if (typeof cb !== 'function') throw new Error('Missing console write callback');
  const ready = write.call(this, chunk, error => {
    trace.push('callback' + (broken ? ':' + errorFields(error) : ''));
    cb(error ?? null);
  });
  trace.push(ready ? 'ready' : 'backpressure');
  return ready;
};
if (mode === 'observe') stdout.on('error', error => trace.push('error:' + errorFields(error)));
if (!broken) stdout.on('drain', () => trace.push('drain'));
const detached = console.debug;
if (detached('%s', 'a'.repeat(131072)) !== undefined) throw new Error('Global method return value');
trace.push('return');
process.once('beforeExit', () => {
  if (!wrote || trace[0] !== 'backpressure' || trace[1] !== 'return' ||
      trace.findIndex(value => value.startsWith('callback')) < 2)
    throw new Error('Console callback ordering');
  if (mode === 'observe' && !trace.at(-1).startsWith('error:')) throw new Error('Missing real pipe error event');
  console.error(JSON.stringify(trace));
});
