if (require('single') !== 7 || require.resolve('single') !== require.resolve('./node_modules/single.js')) {
  throw Error('bare CommonJS file and resolved identity');
}
if (require('nomatch') !== 42 || require.resolve('nomatch') !== require.resolve('../node_modules/nomatch/index.js')) {
  throw Error('empty nearer directory should allow an ancestor package');
}
for (const [name, code] of [['blocked', 'ERR_PACKAGE_PATH_NOT_EXPORTED'], ['broken-config', 'ERR_INVALID_PACKAGE_CONFIG']]) {
  for (const lookup of [require, require.resolve]) {
    let caught;
    try { lookup(name); } catch (error) { caught = error; }
    if (!(caught instanceof Error) || caught.code !== code) throw Error(`decisive nearer package ${name}: ${caught}`);
  }
}
