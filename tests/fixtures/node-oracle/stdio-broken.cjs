'use strict';
const { stdout, stderr } = require('node:process');
const events = [];
function observe(stage, error) {
  if (!(error instanceof Error) || error.code !== 'EPIPE' || error.syscall !== 'write' ||
      !Number.isInteger(error.errno)) throw new Error('unexpected broken-pipe error');
  events.push([stage, error.code, error.errno, error.syscall]);
}
stdout.on('error', error => observe('error', error));
stdout.write(Buffer.alloc(64 * 1024), error => observe('callback', error));
process.once('beforeExit', () => {
  if (events.length !== 2 || events[0][0] !== 'callback' || events[1][0] !== 'error')
    throw new Error('broken-pipe callback and error order');
  stderr.write(JSON.stringify(events) + '\n');
});
