// SPDX-License-Identifier: MIT
// Inject failures before the native parser can publish any content. Observe
// cleanup requests without ever following an unverified filesystem path.
import factory from './factory.mjs';

const reason = new Error('Original error');
reason.code = 'ERR_QAPLET_LIMIT';
const statFailure = new Error('Cannot recheck');
const budget = large => ({
  maxInputBytes:128, maxDecodedBytes:256, maxFileBytes:64, maxEntries:large ? 32768 : 12000,
  maxDepth:32, maxXzMemoryBytes:16
});
class Stats {
  constructor(ino) { this.dev = 1; this.ino = ino; }
  isDirectory() { return true; }
}

for (const large of [false, true]) {
  for (const mode of ['initial', 'lost', 'replaced', 'owned']) {
    let stats = 0, normal = 0, elevated = 0;
    const fs = {
      Stats, mkdirSync(){}, realpathSync(path) { return path; },
      rmSync() { normal++; },
      lstatSync() {
        stats++;
        if (mode === 'initial' && stats === 1) throw reason;
        if (mode === 'lost' && stats === 3) throw statFailure;
        return new Stats(mode === 'replaced' && stats === 3 ? 2 : 1);
      }
    };
    const walk = (_, create) => { create(false); throw reason; };
    const api = factory(walk, budget, () => { elevated++; }, fs, {});
    api.configureLimits({maxEntries:budget(large).maxEntries});
    let failure;
    try { api.extractSync('archive', 'stage', {sha256:'0'.repeat(64)}); }
    catch (e) { failure = e; }
    const owned = mode === 'owned';
    if (failure !== reason || normal !== Number(owned && !large) ||
        elevated !== Number(owned && large) || stats !== (mode === 'initial' ? 1 : 3))
      throw Error('Unsafe archive cleanup ' + mode + ' ' + large);
  }
}
console.log('archive owner ok');
