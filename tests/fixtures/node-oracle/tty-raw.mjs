import process, { stdin, stdout, stderr } from 'node:process';
import tty, { isatty, ReadStream, WriteStream } from 'node:tty';
import { Stream, Readable, Writable } from 'node:stream';

function check(condition, label) {
  if (!condition) throw new Error(label);
}

check(tty.ReadStream === ReadStream && tty.WriteStream === WriteStream && tty.isatty === isatty,
  'module identity');
check(stdin === process.stdin && stdout === process.stdout && stderr === process.stderr,
  'process identity');
check(stdin instanceof ReadStream && stdin instanceof Readable && stdin instanceof Stream,
  'stdin type');
check([stdout, stderr].every(stream => stream instanceof WriteStream &&
  stream instanceof Writable && stream instanceof Stream), 'output type');
check([stdin, stdout, stderr].every((stream, fd) => stream.isTTY === true && isatty(fd)),
  'terminal classification');
check(!isatty(-1) && !isatty(1.5), 'invalid terminal descriptor');
const generalHwm = process.platform === 'win32' ? 16384 : 65536;
check(stdin.readableHighWaterMark === 0 && new Readable().readableHighWaterMark === generalHwm, 'TTY HWM');
check(!stdin.isRaw && stdin.setRawMode(true) === stdin && stdin.isRaw, 'raw enable');

stdin.on('data', chunk => {
  check(chunk.length === 1 && chunk[0] === 3, 'raw Ctrl+C byte');
  stdin.pause();
  if (process.argv[2] === 'manual-restore') {
    check(stdin.setRawMode(false) === stdin && !stdin.isRaw, 'raw disable');
  }
  stdout.write('tty:received\n');
});
stdout.write('tty:ready\n');
