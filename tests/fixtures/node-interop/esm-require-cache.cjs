function assert(condition, message) {
  if (!condition) throw new Error(message);
}

const name = './esm-require-cache.mjs';
const key = require.resolve(name);
assert(!Object.hasOwn(require.cache, key), 'resolution must not publish a cache entry');
const first = require(name);
const entry = require.cache[key];
assert(entry?.exports === first && entry.loaded && entry.filename === key,
  'require(ESM) must publish its exports under the resolved filename');

const replacement = { observable: 'shadow' };
require.cache[key] = { loaded: true, exports: replacement };
assert(require(name) === replacement, 'require must honor a cache replacement');
delete require.cache[key];
const restored = require(name);
assert(restored === first && require.cache[key]?.exports === restored,
  'require must publish the same ESM value after cache deletion');
import(name).then(namespace => {
  assert(namespace === first && namespace.observable === 42, 'the ESM identity must survive cache edits');
});
