// SPDX-License-Identifier: MIT
import process from 'node:process';

// A supervisor can stop this foreground worker with a signal. An anonymous
// input pipe is an alternative when there is no Windows console session.
const args = process.argv.slice(2);
const report = event => console.log(JSON.stringify({event, pid: process.pid}));
if (args.length > 1 || (args.length && !['--control', '--check', '--fail'].includes(args[0]))) {
  console.error('Usage: pulse [--check|--control|--fail]');
  process.exitCode = 2;
} else if (args[0] === '--fail') {
  console.error(JSON.stringify({event: 'startup_failed'}));
  process.exitCode = 1;
} else {
  const input = args[0] === '--control';
  let stopping = false;
  const heartbeat = setInterval(() => report('healthy'), 30000);
  function stop(reason, code = 0) {
    if (stopping) return;
    stopping = true;
    process.exitCode = code;
    clearInterval(heartbeat);
    if (input) process.stdin.destroy();
    console.log(JSON.stringify({event: 'stopping', reason}));
    report('stopped');
  }
  process.on('SIGTERM', () => stop('SIGTERM'));
  process.on('SIGINT', () => stop('SIGINT'));
  if (input) {
    let line = '';
    process.stdin.on('data', chunk => {
      if (stopping) return;
      // The first command owns shutdown, even when the pipe coalesces writes.
      const text = chunk.toString();
      const end = text.indexOf('\n');
      line += end < 0 ? text : text.slice(0, end + 1);
      if (line === 'stop\n' || line === 'stop\r\n') stop('control');
      else if (!'stop\n'.startsWith(line) && !'stop\r\n'.startsWith(line)) {
        stop('invalid_control', 2);
      }
    });
    process.stdin.on('end', () => {
      if (line) stop('invalid_control', 2);
      else stop('eof');
    });
    process.stdin.on('error', () => stop('input_error', 1));
  }
  report('ready');
  if (args[0] === '--check') stop('check');
}
