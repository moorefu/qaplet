const {setTimeout} = await import(process.versions.qaplet ? 'qaplet:timers' : 'node:timers');
const trace = [];
const signal = AbortSignal.timeout(1);
signal.addEventListener('abort', () => {
  trace.push('callback');
  process.nextTick(() => trace.push('tick'));
  Promise.resolve().then(() => trace.push('promise'));
  queueMicrotask(() => trace.push('microtask'));
});
await new Promise(resolve => setTimeout(() => {
  if (trace.join(',') !== 'callback,tick,promise,microtask') throw new Error('native callback checkpoint');
  resolve();
}, 50));
