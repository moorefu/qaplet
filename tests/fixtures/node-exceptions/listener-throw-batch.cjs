const {writeFileSync} = require('node:fs');
const trace = [];
process.on('uncaughtException', (error, origin) => trace.push(['caught', error.message, origin]));
process.on('unhandledRejection', reason => {
  trace.push(['unhandled', reason]);
  if (reason === 'first') throw new Error('listener threw');
});
Promise.reject('first');
Promise.reject('second');
setImmediate(() => writeFileSync(process.argv[2], JSON.stringify(trace)));
