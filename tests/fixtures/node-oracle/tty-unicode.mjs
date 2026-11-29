import process, { stdin, stdout } from 'node:process';

const expected = '中e\u0301🙂\x1b[A\x03';
const oracle = process.argv[2] === 'manual-restore';
if (!oracle) {
  let unsupported;
  try { stdin.setRawMode('io'); } catch (error) { unsupported = error.code; }
  if (unsupported !== 'ERR_QAPLET_UNSUPPORTED' || stdin.isRaw) throw new Error('IO mode');
}
stdin.setRawMode(oracle ? true : 'raw');
stdin.setEncoding('utf8');
let received = '';
stdin.on('data', chunk => {
  received += chunk;
  if (!expected.startsWith(received)) throw new Error('terminal text: ' + JSON.stringify(received));
  if (received === expected) {
    stdin.pause();
    if (oracle) stdin.setRawMode(false);
    stdout.write('tty:text=中e\u0301🙂\n');
  }
});
stdout.write('tty:ready\n');
