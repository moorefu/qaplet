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

function checkRecord(record) {
  assert(record.id === key && record.path === __dirname && record.parent === module,
    'require(ESM) filename, directory and parent');
  assert(Array.isArray(record.paths) && record.paths[0] === require('node:path').join(__dirname, 'node_modules'),
    'require(ESM) local package search path');
  assert(module.children.filter(child => child === record).length === 1, 'single parent edge');
  assert(record.require(name) === first && record.require(name) === first,
    'record.require resolves using the ESM filename');
  assert(record.children.length === 1 && record.children[0] === record, 'single recursive edge');
}
checkRecord(entry);

const replacement = { observable: 'shadow' };
require.cache[key] = { loaded: true, exports: replacement };
assert(require(name) === replacement, 'require must honor a cache replacement');
delete require.cache[key];
const restored = require(name);
assert(restored === first && require.cache[key]?.exports === restored,
  'require must publish the same ESM value after cache deletion');
assert(require.cache[key] !== entry, 'cache deletion replaces the public record');
checkRecord(require.cache[key]);
import(name).then(namespace => {
  assert(namespace === first && namespace.observable === 42, 'the ESM identity must survive cache edits');
});
