import { checkDirection, checkRaw, route } from 'host:tty';
import { writeFileSync } from 'node:fs';

const stdin = process.stdin;
if (stdin.readableHighWaterMark !== 0 || stdin.isRaw || stdin.setRawMode('raw') !== stdin || !stdin.isRaw)
  throw new Error('SDK terminal identity and raw mode');
checkRaw();
if (route === 'exception') throw new Error('terminal fixture exception');
if (route === 'exit') process.exit(17);
if (route === 'failed') process.nextTick(function again() { process.nextTick(again); });
if (route === 'stop' || route === 'close') stdin.on('data', () => { throw new Error('unexpected input'); });
if (route === 'stream-close') {
  stdin.on('data', () => { throw new Error('unexpected terminal input'); });
  const deadline = setTimeout(() => { throw new Error('directional close deadline'); }, 3000);
  stdin.once('close', () => {
    checkDirection();
    clearTimeout(deadline);
    process.stdout.write('tty:input-closed\n');
  });
  setImmediate(() => stdin.destroy());
}
if (route === 'limits') {
  let bytes, objects;
  try { stdin.push(Buffer.from([1, 2, 3])); } catch (error) { bytes = error.code; }
  try { void process.stdout; } catch (error) { objects = error.code; }
  if (bytes !== 'ERR_QAPLET_LIMIT' || objects !== 'ERR_QAPLET_LIMIT')
    throw new Error('TTY limits ' + bytes + ' ' + objects);
}
if (route === 'console-records' || route === 'console-transport' || route === 'console-raw') {
  const rawOnly = route === 'console-raw';
  const expected = rawOnly ? '\x03' : '中e\u0301🙂\x1b[A' + (route === 'console-records' ? '\x1b[A' : '') + '\x03';
  const deadline = setTimeout(() => { throw new Error('Console input deadline'); }, 3000);
  stdin.setEncoding('utf8');
  let received = '';
  stdin.on('data', text => {
    received += text;
    if (!expected.startsWith(received)) throw new Error('Console input ' + JSON.stringify(received));
    if (received === expected) {
      stdin.pause();
      clearTimeout(deadline);
      process.stdout.write(rawOnly ? 'tty:received\n' : 'tty:text=中e\u0301🙂\n');
    }
  });
  if (route !== 'console-records') {
    process.stdout.write('tty:ready\n');
    writeFileSync('node-input.ready', '');
  }
}
if (route === 'console-resize') {
  const out = process.stdout;
  if (String(out.getWindowSize()) !== '80,24') throw new Error('SDK initial terminal size');
  const deadline = setTimeout(() => { throw new Error('SDK terminal resize deadline'); }, 3000);
  out.on('resize', () => {
    if (out.columns !== 100 || out.rows !== 33) return;
    clearTimeout(deadline);
    out.write('tty:resized 100x33\n');
  });
  writeFileSync('resize.ready', '');
}
