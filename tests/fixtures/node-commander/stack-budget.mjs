import { writeFileSync } from 'node:fs';

const retained = [];

function capture(depth) {
  if (depth) return capture(depth - 1);
  const target = {};
  Error.captureStackTrace(target);
  return target.stack;
}

const count = process.argv[2] === 'stack-fit' ? 32 : 4096;
try {
  for (let i = 0; i < count; ++i) retained.push(capture(40));
} catch (error) {
  writeFileSync('stack-caught.txt', 'caught\n');
  throw error;
}

if (retained.length !== count || !retained.every(stack => stack.includes('    at capture')))
  throw new Error('retained stacks must contain the active frames');
writeFileSync('stack-completed.txt', 'done\n');
