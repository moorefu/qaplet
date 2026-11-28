import object, { 'naïve' as naive, 'niño' as child, absentAtRuntime, defined } from './commonjs-strings.cjs';
import * as namespace from './commonjs-strings.cjs';

if (naive !== 1 || child !== 2 || absentAtRuntime !== undefined || defined !== 5)
  throw new Error('CommonJS literal export names or descriptors');
if (object.über !== 3 || object.getter !== 6 || Object.hasOwn(namespace, 'über') || Object.hasOwn(namespace, 'getter'))
  throw new Error('CommonJS syntax-only namespace');
