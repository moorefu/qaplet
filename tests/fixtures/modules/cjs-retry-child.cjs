require('./cjs-cache-child.cjs');
globalThis.cjsFailures = (globalThis.cjsFailures || 0) + 1;
if (!globalThis.cjsRepair) { require.cache[__filename]={exports:'replaced while failing', loaded:true}; throw 'ordinary failure'; }
module.exports = 42;
