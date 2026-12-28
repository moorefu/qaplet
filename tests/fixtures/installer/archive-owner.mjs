// SPDX-License-Identifier: MIT
// Inject failures before the native parser can publish any content. Observe
// cleanup requests without ever following an unverified filesystem path.
import factory from './factory.mjs';

import {inspectSync, configureLimits} from 'qaplet:archive';
import {readFileSync, writeFileSync} from 'node:fs';

const budget = large => ({
  maxInputBytes:128, maxDecodedBytes:256, maxFileBytes:64, maxEntries:large ? 32768 : 12000,
  maxDepth:32, maxXzMemoryBytes:16
});
class Stats {
  constructor(ino) { this.dev = 1; this.ino = ino; }
  isDirectory() { return true; }
}
function check(ok, message) {
  if (!ok) throw new Error(message);
}
for (const large of [false, true]) {
  for (const mode of ['initial', 'realpath', 'canonical', 'mismatch', 'claim', 'lost', 'replaced',
                      'owned', 'cleanup', 'abort', 'frozen', 'primitive', 'probe', 'probe-fail']) {
    const reason = mode === 'primitive' ? 42 : new Error('Original error');
    if (mode === 'frozen') Object.freeze(reason);
    const secondary = new Error('Cleanup failed');
    const signal = {aborted:false};
    let stats = 0, claims = 0;
    const removals = [];
    const fs = {
      Stats, mkdirSync(){},
      realpathSync() {
        if (mode === 'realpath') throw reason;
        return '/canonical';
      },
      lstatSync() {
        stats++;
        if (mode === 'initial' && stats === 1 || mode === 'canonical' && stats === 2) throw reason;
        if (mode === 'lost' && stats === 3) throw secondary;
        return new Stats(mode === 'mismatch' && stats === 2 || mode === 'replaced' && stats === 3 ? 2 : 1);
      }
    };
    const cleanup = (path, dev, ino) => {
      check(path === '/canonical' && dev === 1 && ino === 1, 'unverified identity');
      claims++;
      if (mode === 'claim') throw reason;
      return items => {
        removals.push(items);
        if (['cleanup', 'abort', 'frozen', 'primitive', 'probe-fail'].includes(mode)) throw secondary;
      };
    };
    const walk = (_, create, links, accept) => {
      create(false);
      if (mode === 'probe-fail') return '0'.repeat(64);
      if (mode === 'abort') {
        signal.aborted = true;
        accept('file', 'file', 1);
      }
      throw reason;
    };
    const api = factory(walk, budget, cleanup, fs, {});
    const {maxEntries} = api.configureLimits({maxEntries:budget(large).maxEntries});
    const probe = mode.startsWith('probe');
    const opts = {sha256:'0'.repeat(64), signal};
    let failure;
    try {
      if (probe) api.inspectSync('archive', {...opts, policy:'target', destination:'stage'});
      else api.extractSync('archive', 'stage', opts);
    } catch (e) { failure = e; }
    const invalid = ['initial', 'realpath', 'canonical', 'mismatch'].includes(mode);
    const removed = !invalid && !['claim', 'lost', 'replaced'].includes(mode);
    check(claims === Number(!invalid) && removals.length === Number(removed) &&
      (!removed || removals[0] === (probe ? 0 : maxEntries)), 'unsafe cleanup ' + mode);
    if (mode === 'abort') check(failure.code === 'ABORT_ERR', 'lost abort');
    else if (mode === 'mismatch') check(failure.code === 'ERR_ARCHIVE_DESTINATION', 'canonical mismatch');
    else if (mode === 'probe-fail') check(failure === secondary, 'probe retry');
    else check(failure === reason || failure.cause === reason, 'lost primary ' + mode);
    if (['lost', 'cleanup', 'abort', 'frozen', 'primitive'].includes(mode))
      check(failure.cleanupError === secondary, 'lost cleanup ' + mode);
  }
}
// Exercise the actual native empty-only path against unknown probe contents.
if (JSON.parse(readFileSync('probe.json', 'utf8'))) configureLimits({maxEntries:32768});
const sha256 = JSON.parse(readFileSync('inputs.json', 'utf8'))['ok.tar'];
for (const reject of [true, false]) {
  const destination = reject ? 'probe-error' : 'probe-ok';
  const marker = destination + '/unknown';
  const reason = new Error('callback');
  let failure;
  try {
    inspectSync('ok.tar', {sha256, policy:'target', destination, onEntry() {
      writeFileSync(marker, 'keep');
      if (reject) throw reason;
    }});
  } catch (error) { failure = error; }
  check(failure && readFileSync(marker, 'utf8') === 'keep', 'unknown probe entry removed');
  if (reject) check(failure === reason && failure.cleanupError, 'lost callback or cleanup error');
}
console.log('archive owner ok');
