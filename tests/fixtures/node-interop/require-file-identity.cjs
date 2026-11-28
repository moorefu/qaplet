const fs = require('node:fs');
const path = require('node:path');
const first = require('./require-format.js');
const key = require.resolve('./require-format.js');
if (require.cache[key]?.exports !== first) throw new Error('typeless ESM cache publication');
fs.writeFileSync(path.join(__dirname, 'require-format.js'), 'module.exports = { value: 9 };\n');
const second = require('./require-format.js');
if (first.value !== 7 || second !== first || require.cache[key]?.exports !== second)
  throw new Error('require must retain the accepted ESM file identity after rewrite');
