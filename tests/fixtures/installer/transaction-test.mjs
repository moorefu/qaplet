// SPDX-License-Identifier: MIT
// The same transaction core as the standalone example, with no Salt inputs.
import {readFileSync, writeFileSync} from 'node:fs';
import process from 'node:process';
import {run} from './transaction.mjs';

const hashes = JSON.parse(readFileSync('inputs.json', 'utf8'));
const profile = {
  id: 'fixture',
  releases: [{version:'one', sha256:hashes['v1.zip']}, {version:'two', sha256:hashes['v2.zip']}],
  path: p => p,
  initialize() {},
  health(path, release) {
    if (readFileSync(path + '/version', 'utf8') !== release.version) throw Error('Wrong release');
  }
};
const request = (action, options = {}) => run(profile, {action, root:'instance', ...options});
function check(ok) { if (!ok) throw Error('Bootstrap transaction contract'); }
function rejected(fn, reason) {
  try { fn(); } catch (e) { if (reason.test(e.message)) return e; throw e; }
  throw Error('Missing transaction rejection');
}
const initial = request('install', {version:'one', archive:'v1.zip'});
check(initial.current === 'one');
check(initial.durability === (process.platform === 'win32' ?
  'DIRECTORY_SYNC_ENOTSUP' : 'DIRECTORY_SYNC_SUPPORTED'));
const upgrade = {version:'two', archive:'v2.zip'};
rejected(() => request('upgrade', {...upgrade, interrupt:true}), /interruption/);
const journal = () => readFileSync('instance/state.json', 'utf8');
const pending = journal();
check(request('status').pending === 'two' && request('health').current === 'one');
check(journal() === pending);
const marker = initial.path + '/version';
writeFileSync(marker, 'broken');
rejected(() => request('recover'), /MANUAL_REPAIR_REQUIRED/);
check(journal() === pending);
writeFileSync(marker, 'one');
check(request('recover').recovered && !request('recover').recovered);
writeFileSync(marker, 'broken');
const repair = rejected(() => request('upgrade', {...upgrade, rejectHealth:true}), /MANUAL_REPAIR_REQUIRED/);
check(/health rejection/.test(repair.cause.message));
check(request('status').pending === 'two');
writeFileSync(marker, 'one');
check(request('recover').recovered);
check(request('upgrade', upgrade).current === 'two');
check(request('rollback').current === 'one' && request('health').previous === 'two');
console.log('transaction ok');
