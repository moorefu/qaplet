function assert(condition, label) {
  if (!condition) throw new Error(`builtin ESM live export synchronization: ${label}`);
}
const events = require('node:events');
const { syncBuiltinESMExports } = require('node:module');
assert(typeof syncBuiltinESMExports === 'function', 'CommonJS method');

async function main() {
  const { syncBuiltinESMExports: importedSync } = await import('node:module');
  const namespace = await import('node:events');
  const original = events.EventEmitter;
  const replacement = function Replacement() {};

  assert(importedSync === syncBuiltinESMExports, 'shared method');
  assert(namespace.default === events && namespace.EventEmitter === original, 'initial exports');
  events.EventEmitter = replacement;
  assert(namespace.default.EventEmitter === replacement && namespace.EventEmitter === original, 'no implicit sync');
  assert(syncBuiltinESMExports() === undefined, 'method result');
  assert(namespace.EventEmitter === replacement && namespace.default === events, 'explicit sync');
  events.EventEmitter = original;
  syncBuiltinESMExports();
  assert(namespace.EventEmitter === original, 'restoration');
}

main();
