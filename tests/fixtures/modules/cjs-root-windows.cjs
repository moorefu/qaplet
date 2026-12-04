const driveRoot = process.argv[1].slice(0, 3);
if (!/^[A-Z]:\\$/.test(driveRoot) ||
    __dirname !== driveRoot || module.path !== driveRoot ||
    __filename !== driveRoot + 'entry.cjs' || module.filename !== __filename)
  throw Error('drive-root wrapper metadata');
const child = require('./cjs-root-child.cjs');
if (child.dirname !== driveRoot || child.filename !== driveRoot + 'cjs-root-child.cjs')
  throw Error('drive-root dependency metadata');