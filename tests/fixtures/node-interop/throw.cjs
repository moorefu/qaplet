function assert(value) { if (!value) throw new Error('ordinary ESM error identity contract'); }
globalThis.interopTrace = [];
globalThis.interopError = { marker: 42 };
const key = require.resolve('./throw.mjs');
for (let i = 0; i < 2; i++) {
  let error;
  try { require('./throw.mjs'); } catch (value) { error = value; }
  assert(error === globalThis.interopError);
  assert(!Object.hasOwn(require.cache, key));
}
assert(globalThis.interopTrace.join(',') === 'throw');
import('./throw.mjs').then(() => { throw new Error('unexpected import success'); }, error => {
  assert(error === globalThis.interopError);
  assert(globalThis.interopTrace.join(',') === 'throw');
});
