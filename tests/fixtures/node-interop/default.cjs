function assert(value) { if (!value) throw new Error('ESM require default facade contract'); }
const required = require('./default.mjs');
assert(required.__esModule === true);
assert(Object.getPrototypeOf(required) === null && !Object.isExtensible(required));
assert(Object.keys(required).join(',') === '__esModule,default,increment,value');
const descriptor = Object.getOwnPropertyDescriptor(required, '__esModule');
assert(descriptor.writable && descriptor.enumerable && !descriptor.configurable);
assert(required === require('./default.mjs'));
required.increment();
assert(required.value === 2);
import('./default.mjs').then(namespace => {
  assert(namespace !== required && !Object.hasOwn(namespace, '__esModule'));
  assert(namespace.default === required.default && namespace.value === 2);
  namespace.increment();
  assert(required.value === 3);
});
