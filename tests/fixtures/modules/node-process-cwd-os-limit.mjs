import process from 'node:process';
const before = process.cwd();
const destination = 'q'.repeat(300);
const expectedErrno = { win32: -4064, darwin: -63 }[process.platform] ?? -36;
let caught = false;
try {
  process.chdir(destination);
} catch (error) {
  caught = true;
  if (!(error instanceof Error) || error.code !== 'ENAMETOOLONG' || error.errno !== expectedErrno ||
      error.syscall !== 'chdir' || error.path !== before || error.dest !== destination) {
    throw new Error('actual OS path limit fields');
  }
}
if (!caught || process.cwd() !== before) throw new Error('actual OS path refusal or reuse');
