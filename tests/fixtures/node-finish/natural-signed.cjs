const { appendFileSync } = require('node:fs');
const mark = value => appendFileSync(process.argv[1] + '.trace', value + '\n');
process.on('exit', code => {
  mark('exit:' + code + ':' + process.exitCode);
  process.exitCode = 2147483648;
  mark('signed:' + process.exitCode);
});
