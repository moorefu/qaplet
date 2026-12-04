const path = require('node:path');
const canonical = require.resolve('./value.cjs');
for (const request of ['./missing/../value.cjs', './missing/../extension', './missing/../directory',
                       __dirname + '/missing/../value.cjs', 'legacy', 'sub/missing/../value.cjs']) {
  if (require(request) !== 42) throw Error('CJS lexical lookup failed: ' + request);
}
if (require.resolve('./missing/../value.cjs') !== canonical) throw Error('CJS lexical identity');
if (process.platform === 'win32' && require('.\\missing\\..\\value.cjs') !== 42) throw Error('Windows lexical lookup');
if (require(path.join(__dirname, 'value.cjs')) !== 42) throw Error('absolute control');

const { createRequire } = require('node:module');
for (const resolve of [require.resolve, createRequire(__filename).resolve]) {
  for (const request of ['./value.cjs', '../value.cjs', '.', '..', '..hidden.cjs']) {
    const paths = resolve.paths(request);
    if (paths.length !== 1 || paths[0] !== __dirname) throw Error('relative lookup paths: ' + request);
  }
  for (const request of ['.\\value.cjs', '..\\value.cjs']) {
    const paths = resolve.paths(request);
    const relative = process.platform === 'win32' || request.startsWith('..');
    if (relative ? paths.length !== 1 || paths[0] !== __dirname : paths[0] !== path.join(__dirname, 'node_modules')) {
      throw Error('platform relative lookup paths: ' + request);
    }
  }
  const absolute = path.join(__dirname, 'value.cjs');
  if (resolve(absolute) !== canonical || resolve.paths(absolute)[0] !== path.join(__dirname, 'node_modules')) {
    throw Error('absolute lookup paths');
  }
}
if (require('..hidden.cjs') !== 43) throw Error('two-dot prefix uses parent lookup');
