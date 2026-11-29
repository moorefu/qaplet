import { sample } from 'host:stdio';

const stdout = process.stdout;
stdout.write('queued first\n', () => sample(99));
sample(0);
process.on('beforeExit', () => sample(99));
process.on('exit', code => {
  if (code !== 17) throw new Error('wrong explicit exit code');
  stdout.write('queued during exit\n', () => sample(99));
  sample(1);
});
process.exit(17);
sample(99);
