const {appendFileSync, readFileSync} = require('node:fs');
const {setTimeout: sleep} = require('node:timers/promises');
const log = (...fields) => appendFileSync('events.log', JSON.stringify(fields) + '\n');
const missing = 'missing-ticket-21-entry.data';
const systemError = error => [
  error.name, error.code, error.errno === (process.platform === 'win32' ? -4058 : -2),
  error.syscall, error.path.split(/[\\/]/).pop(), Object.hasOwn(error, 'dest'),
];

try {
  readFileSync(missing);
} catch (error) {
  log('sync', ...systemError(error));
}
process.on('uncaughtException', (error, origin) => log('callback', origin, ...systemError(error)));
const cause = new Error('abort cause');
let pending;
process.on('unhandledRejection', (error, promise) =>
  log('rejection', error.name, error.code, error.cause === cause, promise === pending,
    Object.hasOwn(error, 'errno'), Object.hasOwn(error, 'syscall'), Object.hasOwn(error, 'path')));
try {
  pending = sleep(1, undefined, {signal: AbortSignal.abort(cause)});
  log('returned-promise', pending instanceof Promise);
} catch (error) {
  log('wrong-synchronous-throw', error.name, error.code);
}
setImmediate(() => readFileSync(missing));
