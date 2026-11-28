const {appendFileSync} = require('node:fs');
const error = Object.assign(new TypeError('original-marker'), {code: 'E_ORIGINAL'});
const log = (...fields) => appendFileSync('events.log', JSON.stringify(fields) + '\n');
process.on('uncaughtExceptionMonitor', (value, origin) =>
  log('monitor', value === error, value.name, value.code, origin));
process.on('uncaughtException', (value, origin) =>
  log('uncaught', value === error, value.name, value.code, origin));
process.on('exit', code => log('exit', code));
throw error;
