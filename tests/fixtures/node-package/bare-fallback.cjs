if (require('single') !== 7 || require.resolve('single') !== require.resolve('./node_modules/single.js')) {
  throw Error('bare CommonJS file and resolved identity');
}
if (require('nomatch') !== 42 || require.resolve('nomatch') !== require.resolve('../node_modules/nomatch/index.js')) {
  throw Error('empty nearer directory should allow an ancestor package');
}
if (require.resolve('single', { paths: [__dirname + '/missing', __dirname] }) !== require.resolve('single')) {
  throw Error('paths override should continue after an ordinary miss');
}
for (const [name, code] of [['blocked', 'ERR_PACKAGE_PATH_NOT_EXPORTED'], ['broken-config', 'ERR_INVALID_PACKAGE_CONFIG']]) {
  for (const lookup of [require, require.resolve]) {
    let caught;
    try { lookup(name); } catch (error) { caught = error; }
    if (!(caught instanceof Error) || caught.code !== code) throw Error(`decisive nearer package ${name}: ${caught}`);
  }
}
for (const [name, pathname] of [['missing-target', '/missing-target'], ['invalid-main', '/invalid-main/package.json']]) {
  let caught;
  try { require(name); } catch (error) { caught = error; }
  if (!(caught instanceof Error) || caught.code !== 'MODULE_NOT_FOUND' ||
      !caught.path?.replaceAll('\\', '/').endsWith(pathname) ||
      (name === 'invalid-main' && caught.requestPath !== name)) throw Error(`decisive file miss ${name}: ${caught}`);
}
let slashError;
try { require('single/'); } catch (error) { slashError = error; }
if (slashError?.code !== 'MODULE_NOT_FOUND') throw Error('trailing slash requires a directory');
