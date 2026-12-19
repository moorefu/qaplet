// SPDX-License-Identifier: MIT
import {inspectSync} from 'qaplet:archive';
if (typeof inspectSync !== 'function') throw Error('Missing archive operation');
console.log('archive registered');
