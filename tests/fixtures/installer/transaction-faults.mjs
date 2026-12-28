// SPDX-License-Identifier: MIT
import {lstatSync as stat, mkdirSync, rmSync as remove, writeFileSync} from 'node:fs';
import {extractSync as extract} from 'qaplet:archive';
export {readdirSync} from 'node:fs';

export const fault = {};
export function lstatSync(path, options) {
  if (fault.mode === 'stat' && path.endsWith('/second')) throw fault.reason;
  return stat(path, options);
}
export function extractSync(input, path, options) {
  if (path.endsWith('/second')) {
    fault.layer = path;
    if (fault.mode === 'initial') {
      mkdirSync(path);
      writeFileSync(path + '/unknown', 'keep');
      throw fault.reason;
    }
  }
  return extract(input, path, options);
}
export function rmSync(path, options) {
  if (fault.mode === 'remove' && !path.endsWith('/second')) throw new Error('Cannot remove ' + path);
  remove(path, options);
}
