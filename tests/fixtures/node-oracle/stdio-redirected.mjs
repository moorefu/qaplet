import process, { stdin, stdout, stderr } from 'node:process';
import * as namespace from 'node:process';
import { Readable, Writable } from 'node:stream';

if (process !== globalThis.process || stdin !== process.stdin || stdout !== process.stdout ||
    stderr !== process.stderr || namespace.stdin !== stdin || namespace.stdout !== stdout ||
    namespace.stderr !== stderr || !(stdin instanceof Readable) ||
    !(stdout instanceof Writable) || !(stderr instanceof Writable)) throw new Error('stdio identity');

stdin.on('data', () => { throw new Error('expected an empty input file'); });
stdin.once('end', () => {
  stdout.write(Buffer.from([0x41, 0, 0xc3, 0xa9, 0xff, 0x0a]), error => {
    if (error) throw error;
    stderr.write(Buffer.from([0x45, 0, 0xe4, 0xb8, 0xad, 0x0a]));
  });
});
