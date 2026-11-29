import { platform, stdout } from 'node:process';
import { writeFileSync } from 'node:fs';

const initial = stdout.getWindowSize();
if (initial[0] !== 80 || initial[1] !== 24 || stdout.columns !== 80 || stdout.rows !== 24)
  throw new Error('initial terminal size');

const deadline = setTimeout(() => { throw new Error('terminal resize deadline'); }, 3000);
stdout.on('resize', () => {
  if (stdout.columns !== 100 || stdout.rows !== 33) return;
  const size = stdout.getWindowSize();
  if (size[0] !== 100 || size[1] !== 33) throw new Error('stale terminal size');
  clearTimeout(deadline);
  stdout.write('tty:resized 100x33\n');
});
stdout.write('tty:ready\n');
if (platform === 'win32') writeFileSync('resize.ready', '');
