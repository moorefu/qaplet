const retained = [];

function capture(depth) {
  if (depth) return capture(depth - 1);
  const target = {};
  Error.captureStackTrace(target);
  return target.stack;
}

const count = process.argv[2] === 'stack-fit' ? 32 : 4096;
for (let i = 0; i < count; ++i) retained.push(capture(40));

if (retained.length !== count || !retained.every(stack => stack.includes('    at capture')))
  throw new Error('retained stacks must contain the active frames');
