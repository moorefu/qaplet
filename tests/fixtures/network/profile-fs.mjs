// SPDX-License-Identifier: MIT
import {lockSync} from 'qaplet:fs';
if (typeof lockSync !== 'function') throw Error('Missing fs operation');
console.log('fs registered');
