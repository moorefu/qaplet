import {createInterface} from 'node:readline';
import {observe} from 'host:readline';

const expected = ['ab', '中', '文', 'T'];
let lines = 0;
const rl = createInterface({input: process.stdin, crlfDelay: Infinity});
rl.on('line', value => {
  if (value !== expected[lines++]) throw new Error('Readline changed chunked input');
});
rl.on('close', () => {
  if (lines !== expected.length) throw new Error('Readline lost input');
  observe(1);
});
