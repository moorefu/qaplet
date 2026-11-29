import * as bare from 'module';
import * as prefixed from 'node:module';
const { builtinModules, isBuiltin } = bare;
function check(value) { if (!value) throw new Error('builtin discovery contract'); }
check(bare === prefixed && bare.builtinModules === prefixed.builtinModules);
check(Object.isFrozen(builtinModules));
const expectedBuiltins = process.argv[2];
if (expectedBuiltins !== undefined) check(JSON.stringify(builtinModules) === expectedBuiltins);
check(isBuiltin('module') && isBuiltin('node:module'));
for (const name of builtinModules) check(isBuiltin(name));
for (const value of [null, undefined, 1, {}, new String('module'), 'node:node:module', 'qaplet:runtime', 'no-such-builtin', 'test', 'test/reporters', 'sqlite', 'sea', 'quic', 'node:quic', 'module\0']) check(!isBuiltin(value));
let coerced = 0;
check(!isBuiltin({ toString() { ++coerced; throw new Error('must not coerce'); } }) && coerced === 0);
check(typeof bare.__qaplet_missing_sentinel === 'undefined');
try { bare.__qaplet_missing_sentinel(); throw new Error('missing call succeeded'); }
catch (error) { check(error instanceof TypeError && error.code === undefined); }
