// SPDX-License-Identifier: MIT
// Used only in the CLI fixture. Match the real bootstrap profile contract.
import { readFileSync, writeFileSync } from 'node:fs';
import { fault } from './journal-faults.mjs';

const hashes = JSON.parse(readFileSync('inputs.json', 'utf8'));
const mode = readFileSync('fault-mode', 'utf8');
if (mode) fault.unlock = Error('unlock fault');
if (mode === 'double') Object.assign(fault, {skipCleanup:1, cleanup:Error('cleanup fault')});
export const salt = {
  id:'journal-cli', initialize() {}, path:path => path,
  releases:['one', 'two'].map((version, i) => ({version, sha256:hashes['v' + (i + 1) + '.zip']})),
  health(path, release) {
    if (mode === 'getter') {
      const error = Error();
      Object.defineProperty(error, 'message', {get() { throw Error('unsafe getter'); }});
      throw error;
    }
    if (mode === 'proxy') throw new Proxy({}, {
      get() { throw Error('unsafe get'); },
      getOwnPropertyDescriptor() { throw Error('unsafe descriptor'); }
    });
    if (mode === 'activation' && release.version === 'two') {
      writeFileSync(path.slice(0, -'payload'.length) + 'unknown', 'keep');
      throw Error('Rejected activation');
    }
    if (mode === 'activation' || mode === 'repair' || readFileSync(path + '/version', 'utf8') !== release.version)
      throw Error('Invalid release');
  }
};
