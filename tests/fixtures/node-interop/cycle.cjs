function assert(value) { if (!value) throw new Error('sync cycle and require reentry contract'); }
globalThis.interopTrace = [];
let reentries = 0;
globalThis.interopReentry = () => {
  let error;
  try { require('./cycle-a.mjs'); } catch (value) { error = value; }
  assert(error instanceof Error && error.code === 'ERR_REQUIRE_CYCLE_MODULE');
  reentries++;
};
const value = require('./cycle-a.mjs');
assert(value.read() === 42 && reentries === 1);
assert(value === require('./cycle-a.mjs'));
assert(globalThis.interopTrace.join(',') === 'b,a');
