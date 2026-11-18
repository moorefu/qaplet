if (typeof require !== 'function' || exports !== this || module.exports !== exports || require.main !== module || module.id !== '.') throw new Error('CJS entry shape');
if (new.target !== undefined || arguments.length !== 5) throw new Error('CJS function body');
const child = require('./support-child.js');
if (child !== 42) throw new Error('exact .js require');
