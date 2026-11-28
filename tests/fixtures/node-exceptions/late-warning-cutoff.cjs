const {writeFileSync} = require('node:fs');
const trace = [];
const first = Promise.reject('first');
const second = Promise.reject('second');
process.on('unhandledRejection', reason => trace.push(['unhandled', reason]));
process.on('rejectionHandled', promise => {
  trace.push(['handled', promise === first ? 'first' : 'second']);
  if (promise === first) {
    second.catch(() => trace.push('second catch'));
    queueMicrotask(() => trace.push('from first handled job'));
  }
});
setImmediate(() => {
  first.catch(() => trace.push('first catch'));
  Promise.reject('third');
  setImmediate(() => writeFileSync(process.argv[2], JSON.stringify(trace)));
});
