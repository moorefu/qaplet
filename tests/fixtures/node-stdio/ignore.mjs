import { stdin, stdout, stderr } from 'node:process';
import { Readable, Writable } from 'node:stream';
import { sample } from 'host:stdio';

if (!(stdin instanceof Readable) || !(stdout instanceof Writable) || !(stderr instanceof Writable))
  throw new Error('ignore must provide three Stream objects');
if (stdin !== process.stdin || stdout !== process.stdout || stderr !== process.stderr) throw new Error('identity');
sample(0);
stdin.on('data', () => { throw new Error('ignored stdin returned data'); });
stdin.on('end', () => {
  stdout.write(Buffer.from([65, 0, 255]), error => {
    if (error) throw error;
    stderr.write('discarded 中', error => {
      if (error) throw error;
      sample(1);
    });
  });
});
