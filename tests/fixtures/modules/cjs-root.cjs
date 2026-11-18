if (__dirname !== '/' || module.path !== '/' || __filename !== '/entry.cjs' || module.filename !== __filename) throw Error('root wrapper metadata');
const child = require('./cjs-root-child.cjs');
if (child.dirname !== '/' || child.filename !== '/cjs-root-child.cjs') throw Error('root dependency metadata');
