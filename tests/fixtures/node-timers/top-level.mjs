import * as fs from 'node:fs';

// Use the asynchronous file interface each Runtime currently exposes.
const read = typeof fs.readFile === 'function'
  ? () => new Promise((resolve, reject) => fs.readFile(process.argv[1], error => {
      if (error) reject(error);
      else resolve();
    }))
  : () => stdin.read(1).promise;
const stdin = typeof fs.readFile === 'function' ? undefined : (await import('qaplet:stdio')).stdin;

const top = [];
const withinIO = [];
const timeout = new Promise(resolve => setTimeout(() => { top.push('timeout'); resolve(); }, 1));
const immediate = new Promise(resolve => setImmediate(() => { top.push('immediate'); resolve(); }));
const io = read().then(() => {
  top.push('io');
  return new Promise((resolve, reject) => {
    process.nextTick(() => withinIO.push('tick'));
    queueMicrotask(() => withinIO.push('microtask'));
    setImmediate(() => withinIO.push('immediate'));
    setTimeout(() => {
      withinIO.push('timeout');
      if (withinIO.join() !== 'microtask,tick,immediate,timeout') {
        reject(new Error('I/O checkpoint order: ' + withinIO.join()));
      } else resolve();
    }, 1);
  });
});

await Promise.all([timeout, immediate, io]);
const allowed = new Set([
  'timeout,immediate,io', 'timeout,io,immediate',
  'immediate,timeout,io', 'immediate,io,timeout',
  'io,timeout,immediate', 'io,immediate,timeout',
]);
if (!allowed.has(top.join())) throw new Error('top-level race: ' + top.join());
