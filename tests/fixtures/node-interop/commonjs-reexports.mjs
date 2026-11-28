import assigned, { 'naïve' as direct } from './cjs-reexports/assign.cjs';
import { 'niño' as spread } from './cjs-reexports/spread.cjs';
import { defined as star } from './cjs-reexports/star.cjs';
import * as helper from './cjs-reexports/helper.cjs';

if (direct !== 1 || spread !== 2 || star !== 5 || assigned.über !== 3)
  throw new Error('CommonJS reexport syntax');
if (Object.keys(helper).join(',') !== 'default,module.exports' || helper.default.naïve !== 1)
  throw new Error('Computed properties from the helper must stay on the default object');
