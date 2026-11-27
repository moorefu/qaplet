const { appendFileSync } = require('node:fs');
process.exitCode = 0;
process.on('exit', code => {
  appendFileSync(process.argv[1] + '.trace', 'exit:' + code + ':' + process.exitCode + '\n');
  throw new Error('natural-exit-hook-failure');
});
