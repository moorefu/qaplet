import exported, { direct, bracket, 'module.exports' as marker } from './commonjs-names.cjs';
import * as namespace from './commonjs-names.cjs';
import { createRequire } from 'node:module';

function assert(condition, label) {
  if (!condition) throw new Error(`CommonJS namespace: ${label}`);
}

const require = createRequire(import.meta.url);
assert(exported === marker && exported === require('./commonjs-names.cjs'), 'default and marker identity');
assert(direct === 1 && bracket === 2, 'static names');
assert(exported.computed === 3 && Object.keys(namespace).join(',') === 'bracket,default,direct,module.exports',
       'computed property stays on the default object');
exported.direct = 4;
assert(exported.direct === 4 && direct === 1 && namespace.direct === 1, 'named value is a snapshot');
