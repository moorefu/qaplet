exports.phase = 'loading';
const b = require('./cjs-cycle-b.cjs');
if (b.phase !== 'loading' || b.parent !== module || module.children[0] !== require.cache[b.filename]) throw Error('partial cycle');
module.exports = {phase:'ready', child:b};
if (require.cache[__filename].exports !== module.exports) throw Error('replacement');
