import { stdin, stdout } from 'node:process';

for await (const data of stdin) {
  if (!Buffer.isBuffer(data)) throw new Error('expected a byte Buffer');
  stdout.write(data);
}
