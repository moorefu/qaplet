const {writeFileSync} = require('node:fs');
const trace = [];
const first = Promise.reject('first');
const second = Promise.reject('second');
process.on('unhandledRejection', (reason, promise) => {
  trace.push(['unhandled', reason, promise === (reason === 'first' ? first : second)]);
  if (promise === first) second.catch(() => trace.push('second caught'));
});
process.on('rejectionHandled', () => trace.push('unexpected late'));
setImmediate(() => writeFileSync(process.argv[2], JSON.stringify(trace)));
