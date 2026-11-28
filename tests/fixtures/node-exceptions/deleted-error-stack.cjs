const {writeFileSync} = require('node:fs');
const trace = [];
const reason = new TypeError('underlying');
delete reason.stack;
process.on('uncaughtExceptionMonitor', (error, origin) =>
  trace.push(['monitor', error === reason, error.name, error.code ?? null, origin]));
process.on('uncaughtException', (error, origin) =>
  trace.push(['caught', error === reason, error.name, error.code ?? null, origin]));
Promise.reject(reason);
setImmediate(() => writeFileSync(process.argv[2], JSON.stringify(trace)));
