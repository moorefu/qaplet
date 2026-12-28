// SPDX-License-Identifier: MIT
import {existsSync, mkdirSync, readFileSync, renameSync, writeFileSync} from 'node:fs';
import {run} from './transaction.mjs';
import {fault} from './transaction-faults.mjs';

function check(ok, label) {
  if (!ok) throw new Error(label + ' ' + fault.mode);
}
const pins = JSON.parse(readFileSync('inputs.json', 'utf8'));
const profile = {
  id:'fixture', initialize() {}, path:p => p,
  releases:['one', 'two'].map((version, i) => ({version, sha256:pins['v' + (i + 1) + '.zip']})),
  health(path, release) {
    check(readFileSync(path + '/version', 'utf8') === release.version, 'health');
  }
};
const root = 'box';
const first = run(profile, {root, action:'install', archive:'v1.zip', version:'one'});
const upgrade = {root, action:'upgrade', archive:'v2.zip', version:'two'};
for (const mode of ['initial', 'stat', 'replaced', 'parent', 'remove', 'ordinary']) {
  Object.assign(fault, {mode, reason:new Error('rejected ' + mode), layer:null});
  const layers = ['first', 'second'].map(name => ({
    name, reader:'v2.zip', options:{sha256:pins['v2.zip']},
    check() {
      if (name !== 'second') return;
      if (mode === 'replaced' || mode === 'parent') {
        const path = mode === 'parent' ? fault.layer.slice(0, -7) : fault.layer;
        renameSync(path, path + '-moved');
        mkdirSync(path);
        writeFileSync(path + '/unknown', 'keep');
      }
      throw fault.reason;
    }
  }));
  let failure;
  try { run(profile, {...upgrade, layers}); } catch (e) { failure = e; }
  check(failure === fault.reason, 'lost original rejection');
  const fresh = fault.layer.slice(0, -7);
  if (mode === 'ordinary') check(!existsSync(fresh) && !failure.cleanupErrors, 'ordinary rollback');
  else {
    check(failure.cleanupErrors?.length, 'missing cleanup diagnostics');
    if (mode === 'remove') {
      check(failure.cleanupErrors.length === 3 && !existsSync(fault.layer), 'independent layer cleanup');
    } else if (mode === 'stat') check(existsSync(fault.layer + '/version'), 'unverified layer removed');
    else {
      const unknown = mode === 'parent' ? fresh : fault.layer;
      check(readFileSync(unknown + '/unknown', 'utf8') === 'keep', 'unknown entry removed');
    }
    if (mode !== 'remove') check(!existsSync(fresh + '/payload'), 'partial cleanup');
  }
  const state = run(profile, {root, action:'health'});
  check(state.current === 'one' && state.pending === null && state.path === first.path, 'old selection');
}
check(run(profile, upgrade).current === 'two', 'retry');
console.log('transaction owner ok');
