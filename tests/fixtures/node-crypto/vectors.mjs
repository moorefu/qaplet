// SPDX-License-Identifier: MIT
import crypto, {createHash} from 'node:crypto';
import {createHash as bare} from 'crypto';
import local from './crypto.cjs';

function check(ok, label) {
  if (!ok) throw Error('SHA-256 ' + label);
}

check(local.builtin === crypto && local.prefixed === crypto && bare === createHash,
      'mixed CJS/ESM identity');

check(local.fileDigest() === '54acfbfedc4d8da40f76f275e1a98f10af8ef1fb9fb39e5a67a00aabcbe6597c',
      'chunked file');

console.log('sha256', ...local.exercise(createHash, process.release.name === 'node' ? 'Error' : 'TypeError'));
