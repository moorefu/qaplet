function assert(value) { if (!value) throw new Error('ESM module.exports string export contract'); }
const selected = require('./module-exports.mjs');
assert(selected.value === 42 && selected.named === undefined && selected.__esModule === undefined);
assert(selected === require('./module-exports.mjs'));
assert(require.cache[require.resolve('./module-exports.mjs')]?.exports === selected);
import('./module-exports.mjs').then(namespace => {
  assert(namespace['module.exports'] === selected);
  assert(namespace.named === 7 && namespace.default.hidden === true);
  assert(namespace !== selected);
});
