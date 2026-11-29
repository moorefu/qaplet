import { sample } from 'host:stdio';

const stdin = process.stdin;
try {
  void process.stdout;
  throw new Error('Stream object budget exceeded');
} catch (error) {
  if (!(error instanceof RangeError) || error.code !== 'ERR_QAPLET_LIMIT') throw error;
}
sample(0);
const received = [];
for await (const data of stdin) received.push(data);
if (Buffer.concat(received).toString('hex') !== '00c3a9ff4100e4b8ad0a') throw new Error('input bytes changed');
sample(1);
