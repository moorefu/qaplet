import { spawn } from 'node:child_process';

const [file, ...args] = process.argv.slice(2);
let child;
try {
  child = spawn(file, args, { stdio: ['inherit', 'ignore', 'ignore'] });
} catch (error) {
  if (error.code !== 'ERR_QAPLET_UNSUPPORTED') throw error;
  process.stdout.write('spawn inherit: unsafe pipe refused\n');
}

if (child) {
  const status = await new Promise((resolve, reject) => {
    child.once('error', reject);
    child.once('close', resolve);
  });
  throw Error('unsafe inherited pipe was accepted, child status ' + status);
}
