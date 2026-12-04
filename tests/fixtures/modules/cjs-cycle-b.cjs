const a = require('./cjs-cycle.cjs');
module.exports = {phase:a.phase, parent:module.parent, filename:__filename};
