// SPDX-License-Identifier: MIT
import { existsSync, mkdirSync, readdirSync, readFileSync } from 'node:fs';
import { run } from './transaction-probe.mjs';
import { fault } from './journal-faults.mjs';
import { writeAtomicSync } from './journal-probe.mjs';

mkdirSync('journal');
const write = text => writeAtomicSync('journal', 'note', text);
function check(ok) { if (!ok) throw Error('Journal write contract'); }
function fail(fields, expected) {
  Object.assign(fault, {write:null, close:null, cleanup:null}, fields);
  let caught;
  try { write('new'); }
  catch (error) { caught = error; }
  check(caught && readFileSync('journal/note', 'utf8') === expected);
  check(readdirSync('journal').join() === 'note');
  return caught;
}

write('old');
const full = Error('disk full'), close = Error('close'), cleanup = Error('cleanup');
check(fail({write:full}, 'old') === full);
check(fail({close}, 'old') === close);
for (const fields of [{write:full, close}, {write:full, cleanup}]) {
  const error = fail(fields, 'old');
  check(error instanceof AggregateError && error.cause === full &&
        error.errors[0] === full && error.errors[1] === (fields.close ?? cleanup));
}
const late = fail({cleanup}, 'new');
check(late.published && late.code === 'ERR_AFTER_REPLACE' && late.cause === cleanup);
// Inject at run() boundaries too. A lock close failure must not hide a
// completed selection, even if cleanup after the replace already failed.
const pins = JSON.parse(readFileSync('inputs.json', 'utf8'));
const profile = {
  id:'journal-test', initialize() {}, path:p => p,
  releases:['one', 'two'].map((version, i) => ({version, sha256:pins['v' + (i + 1) + '.zip']})),
  health(path, release) {
    check(readFileSync(path + '/version', 'utf8') === release.version);
  }
};
const root = 'bootstrap';
function invoke(action, fields, options = {}) {
  Object.assign(fault, {write:null, close:null, cleanup:null, unlock:null, skipCleanup:0}, fields);
  return run(profile, {root, action, ...options});
}
function rejected(action, fields, options) {
  try { invoke(action, fields, options); }
  catch (error) { return error; }
  throw Error('Expected a journal failure');
}
const install = {archive:'v1.zip', version:'one'};
const first = rejected('install', {write:full, cleanup}, install);
check(!existsSync(root));
const initPreserved = first instanceof AggregateError && first.cause === full &&
  first.errors[0] === full && first.errors[1] === cleanup;
check(invoke('install', {}, install).current === 'one');
const unlock = Error('unlock');
// The first replacement records pending intent. Fail on the second.
const committed = rejected('upgrade', {cleanup, skipCleanup:1, unlock}, {archive:'v2.zip', version:'two'});
const current = invoke('health', {});
check(current.current === 'two' && current.previous === 'one' && current.pending === null);
check(!invoke('recover', {}).recovered && invoke('rollback', {}).current === 'one');
const commitPreserved = committed instanceof AggregateError &&
  committed.code === 'ERR_AFTER_REPLACE' && committed.published === true &&
  committed.cause === committed.errors[0] && committed.cause.published === true &&
  committed.cause.cause === cleanup && committed.errors[1] === unlock;
console.log(JSON.stringify({initPreserved, commitPreserved, active:current.current, rollback:'one'}));
check(initPreserved && commitPreserved);
// The selected path must not be resolved again after publication.
let pathCalls = 0;
profile.path = path => {
  if (++pathCalls > 1) throw Error('Repeated path after commit');
  return path;
};
const onlyUnlock = rejected('rollback', {unlock});
check(pathCalls === 1);
profile.path = p => p;
const selected = invoke('health', {});
check(selected.current === 'two' && selected.previous === 'one' && selected.pending === null);
const unlockPreserved = onlyUnlock.published === true && onlyUnlock.code === 'ERR_AFTER_REPLACE' &&
  onlyUnlock.cause === unlock;
const readOnly = rejected('status', {unlock});
const noChange = rejected('recover', {unlock});
check(readOnly === unlock && noChange === unlock && !readOnly.published);
check(invoke('status', {}).current === 'two');
const before = readdirSync('.').sort().join();
const profileError = Error('profile');
let caught;
try {
  run({...profile, get id() { throw profileError; }}, {root:'bad-profile', action:'install', ...install});
} catch (error) { caught = error; }
const noResidue = caught === profileError && readdirSync('.').sort().join() === before;
console.log(JSON.stringify({unlockPreserved, noResidue, readOnly:!readOnly.published}));
check(unlockPreserved && noResidue);
console.log('journal ok');
