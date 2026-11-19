const path = require('node:path');
const canonical = require.resolve('./value.cjs');
for (const request of ['./missing/../value.cjs', './missing/../extension', './missing/../directory',
                       __dirname + '/missing/../value.cjs', 'legacy', 'sub/missing/../value.cjs']) {
  if (require(request) !== 42) throw Error('CJS lexical lookup failed: ' + request);
}
if (require.resolve('./missing/../value.cjs') !== canonical) throw Error('CJS lexical identity');
if (process.platform === 'win32' && require('.\\missing\\..\\value.cjs') !== 42) throw Error('Windows lexical lookup');
if (require(path.join(__dirname, 'value.cjs')) !== 42) throw Error('absolute control');
