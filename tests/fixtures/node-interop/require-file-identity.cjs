const fs = require('node:fs');
const path = require('node:path');
const first = require('./require-format.js');
fs.writeFileSync(path.join(__dirname, 'require-format.js'), 'module.exports = { value: 9 };\n');
const second = require('./require-format.js');
if (first.value !== 7 || second !== first || second.value !== 7)
  throw new Error('require must retain the accepted ESM file identity after rewrite');
