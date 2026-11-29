import { Buffer } from 'node:buffer';
import { output, report } from 'host:node-example';
import { onEvent } from 'qaplet:events';

const event = await new Promise(resolve => onEvent(resolve));
if (event.type !== 7 || event.token !== 18446744073709551615n || report(event.payload) !== 'Host copied') {
  throw new Error('unexpected Host event or result');
}

const input = await new Promise((resolve, reject) => {
  const chunks = [];
  process.stdin.on('error', reject);
  process.stdin.on('data', chunk => chunks.push(chunk));
  process.stdin.on('end', () => resolve(Buffer.concat(chunks)));
});

const attached = process[output];
const ignored = output === 'stdout' ? process.stderr : process.stdout;
const write = (stream, bytes) => new Promise((resolve, reject) => {
  stream.write(bytes, error => error ? reject(error) : resolve());
});
await write(ignored, 'ignored output\n');
await write(attached, Buffer.concat([Buffer.from('JS:'), input, Buffer.from(event.payload)]));
process.exitCode = 17;
