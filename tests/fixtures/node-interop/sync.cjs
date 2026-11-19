function assert(value) { if (!value) throw new Error('synchronous require(ESM) contract'); }
globalThis.interopTrace = ['before'];
Promise.resolve().then(() => globalThis.interopTrace.push('outer-job'));
const first = require('./sync.mjs');
globalThis.interopTrace.push('after');
assert(first.shared.value === 42);
assert(first === require('./sync.mjs'));
assert(!Object.hasOwn(first, '__esModule'));
assert(globalThis.interopTrace.join(',') === 'before,dep,esm,after');
import('./sync.mjs').then(namespace => {
  assert(namespace === first);
  assert(namespace.shared === first.shared);
  assert(globalThis.interopTrace.join(',') === 'before,dep,esm,after,outer-job,module-job');
});
