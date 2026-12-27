// SPDX-License-Identifier: MIT
// Run beside the staged source files on Ubuntu before packing.
import {readFileSync, writeFileSync} from 'node:fs';
import {series} from './samples.mjs';

const page = readFileSync('page.html', 'utf8');
// The generator emits numbers and fixed keys only. Never insert user data as HTML.
writeFileSync('index.html', page.replace('SAMPLE_ROWS', [...series()].join('')), {flag: 'wx'});
