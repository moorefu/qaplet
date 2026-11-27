const lookup = __dirname + '/lookup\\path';
const resolved = require.resolve('ordinary-lookup', { paths: [lookup] });
if (resolved !== lookup + '/node_modules/ordinary-lookup/index.js') {
  throw Error('resolve did not use the native lookup directory');
}
