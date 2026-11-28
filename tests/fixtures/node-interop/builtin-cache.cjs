const events = require('node:events');
const { syncBuiltinESMExports } = require('node:module');
const original = events.EventEmitter;

function assert(condition, label) {
  if (!condition) throw new Error(`builtin ESM cache synchronization: ${label}`);
}

async function main() {
  const beforeImport = function BeforeImport() {};
  events.EventEmitter = beforeImport;
  const namespace = await import('node:events');
  assert(namespace.default === events && namespace.EventEmitter === beforeImport, 'first import');

  const fake = { EventEmitter: function Fake() {} };
  require.cache.events = { exports: fake };
  delete events.EventEmitter;
  events.added = 9;
  assert(namespace.EventEmitter === beforeImport, 'no automatic binding update');
  syncBuiltinESMExports();
  assert(Object.hasOwn(namespace, 'EventEmitter') && namespace.EventEmitter === undefined, 'deleted own slot');
  assert(!Object.hasOwn(namespace, 'added') && namespace.default.added === 9, 'added property');
  assert(require('events') === fake && require('node:events') === events && namespace.default === events,
         'bare replacement and canonical providers');

  events.EventEmitter = original;
  delete events.added;
  delete require.cache.events;
  syncBuiltinESMExports();
  assert(namespace.EventEmitter === original, 'restoration');
}

main();
