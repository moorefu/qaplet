// SPDX-License-Identifier: MIT
// The same transaction core as the standalone example, with no Salt inputs.
import {readFileSync, readdirSync, renameSync, rmSync, writeFileSync} from 'node:fs';
import {writeAtomicSync} from './journal.mjs';
import {lockSync} from 'qaplet:fs';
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
// Preflight, lock, payload and publication use one request snapshot.
const reads = {}, snapshot = {};
const source = {root:'alpha', action:'install', version:'one', archive:'v1.zip', signal:{aborted:false},
  layers:[], interrupt:false, rejectHealth:false};
for (const name of Object.keys(source)) Object.defineProperty(snapshot, name, {get() {
  reads[name] = (reads[name] ?? 0) + 1;
  if (name === 'root' && reads[name] > 1) return 'beta';
  return source[name];
}});
const beta = run(profile, {...source, root:'beta'});
const elsewhere = readdirSync('beta').sort().join();
const selected = run(profile, snapshot);
check(Object.keys(source).every(name => reads[name] === 1));
check(selected.path.startsWith('alpha/') && readdirSync('beta').sort().join() === elsewhere);
function health(root) {
  return run(profile, {root, action:'health', get archive() { throw Error('Unused archive'); },
    get signal() { throw Error('Unused signal'); }, get version() { throw Error('Unused version'); }});
}
check(health('alpha').path === selected.path && health('beta').path === beta.path);
const mutable = {...source, root:'gamma'};
const changingRequest = {...profile, initialize() {
  Object.assign(mutable, {root:'beta', action:'upgrade', version:'two', archive:'v2.zip',
    layers:[null], signal:{aborted:true}, interrupt:true, rejectHealth:true});
}};
const result = run(changingRequest, mutable);
check(result.current === 'one' && result.path === health('gamma').path &&
      health('beta').path === beta.path && readdirSync('beta').sort().join() === elsewhere);
const initial = request('install', {version:'one', archive:'v1.zip'});
check(initial.current === 'one');
check(initial.durability === (process.platform === 'win32' ?
  'DIRECTORY_SYNC_ENOTSUP' : 'DIRECTORY_SYNC_SUPPORTED'));
const upgrade = {version:'two', archive:'v2.zip'};
const files = () => readdirSync('instance').sort().join();
const text = () => readFileSync('instance/note', 'utf8');
writeAtomicSync('instance', 'note', 'first');
const baseline = files();
rejected(() => writeAtomicSync('instance', '../note', 'invalid'), /portable/);
if (process.platform === 'win32') {
  const lock = lockSync('instance/note');
  let error;
  try { writeAtomicSync('instance', 'note', 'busy'); }
  catch (reason) { error = reason; }
  finally { lock.close(); }
  check(error?.code && !error.published && text() === 'first' && files() === baseline);
}
writeAtomicSync('instance', 'note', 'second');
check(text() === 'second' && files() === baseline);
for (const phase of ['start', 'entry', 'health']) {
  const signal = {aborted:phase === 'start'};
  const cancellable = {
    ...profile,
    onEntry() { if (phase === 'entry') signal.aborted = true; },
    health(path, release) {
      profile.health(path, release);
      if (phase === 'health' && release.version === 'two') signal.aborted = true;
    }
  };
  const error = rejected(() => run(cancellable, {...upgrade, action:'upgrade', root:'instance', signal}), /cancelled/);
  check(error.name === 'AbortError' && error.code === 'ABORT_ERR');
  check(request('health').current === 'one' && request('status').pending === null && files() === baseline);
}
const layer = {
  name:'extra', reader:'v1.zip',
  check() { throw Error('Cancelled layer published'); }
};
for (const signal of [undefined, {aborted:false}]) {
  let reads = 0;
  const options = {sha256:hashes['v1.zip'], get signal() {
    if (++reads !== 1) throw Error('Layer signal read twice');
    return {aborted:true};
  }};
  const stop = () => request('upgrade', {...upgrade, signal, layers:[{...layer, options}]});
  const stopped = rejected(stop, /cancelled/);
  check(reads === 1 && stopped.code === 'ABORT_ERR' && files() === baseline && request('health').current === 'one');
}
// Merging cancellation must not broaden policy or drop limits. The
// archive reader accepts inherited options except for the two opt-ins.
function rejectLayer(options, signal, code) {
  const attempt = () => request('upgrade', {...upgrade, signal, layers:[{...layer, options}]});
  const error = rejected(attempt, /.*/);
  check(error.code === code && files() === baseline && request('health').current === 'one');
}
for (const signal of [undefined, {aborted:false}]) {
  for (const key of ['maxBytes', 'maxInputBytes']) {
    const options = {sha256:hashes['v1.zip']};
    if (key === 'maxBytes') Object.setPrototypeOf(options, {maxBytes:0});
    else Object.defineProperty(options, key, {value:1});
    rejectLayer(Object.freeze(options), signal, 'ERR_ARCHIVE_LIMIT');
  }
  for (const own of [false, true]) {
    const reads = [], local = {aborted:false};
    const values = {
      sha256:hashes['v1.zip'], policy:'target', allowSymlinks:true, signal:local,
      onEntry() { local.aborted = true; }
    };
    const parent = {};
    const options = Object.create(parent);
    const order = ['policy', 'sha256', 'maxEntries', 'maxBytes', 'maxFileBytes', 'onEntry',
      'signal', 'allowSymlinks', 'maxInputBytes', 'maxDecodedBytes', 'maxDepth', 'maxXzMemoryBytes', 'maxNodes'];
    for (const key of order) {
      Object.defineProperty(own ? options : parent, key, {get() {
        check(this === options);
        reads.push(key);
        return values[key];
      }});
    }
    Object.defineProperty(options, 'unrelated', {enumerable:true, get() { throw Error('Unused option'); }});
    rejectLayer(Object.freeze(options), signal, 'ABORT_ERR');
    const expected = own ? order : order.filter(k => k !== 'policy' && k !== 'allowSymlinks');
    check(local.aborted && reads.join() === expected.join());
  }
  const local = {aborted:true};
  rejectLayer(Object.freeze({sha256:hashes['v1.zip'], signal:local}), signal, 'ABORT_ERR');
}
console.log('layer options ok');
rejected(() => request('upgrade', {...upgrade, interrupt:true}), /interruption/);
const journal = () => readFileSync('instance/state.json', 'utf8');
const pending = journal();
check(request('status').pending === 'two' && request('health').current === 'one');
check(journal() === pending);
const marker = initial.path + '/version';
writeFileSync(marker, 'broken');
const damaged = rejected(() => request('recover'), /MANUAL_REPAIR_REQUIRED/);
check(damaged.cause.message === 'Wrong release');
check(journal() === pending);
writeFileSync(marker, 'one');
function once(action) {
  let calls = 0;
  const result = run({...profile, path(path) {
    if (++calls > 1) throw Error('Repeated path after commit');
    return path;
  }}, {action, root:'instance'});
  check(calls === 1 && result.path === initial.path);
  return result;
}
check(once('recover').recovered && !request('recover').recovered);
writeFileSync(marker, 'broken');
const repair = rejected(() => request('upgrade', {...upgrade, rejectHealth:true}), /MANUAL_REPAIR_REQUIRED/);
check(/health rejection/.test(repair.cause.message));
check(repair instanceof AggregateError && repair.errors[0] === repair.cause &&
      repair.errors[1].cause.message === 'Wrong release');
check(request('status').pending === 'two');
writeFileSync(marker, 'one');
check(request('recover').recovered);
// The final cancellation poll is application code, too. A synchronous
// directory change there must be observed before publishing a selection.
for (const action of ['upgrade', 'rollback']) {
  if (action === 'rollback') check(request('upgrade', upgrade).current === 'two');
  const selected = request('status').current;
  let target, moved;
  const changing = {...profile, health(path, release) {
    profile.health(path, release);
    if (release.version !== selected) target = path;
  }};
  const signal = {get aborted() {
    if (target && !moved) {
      renameSync(target, 'moved-payload');
      moved = target;
    }
    return false;
  }};
  const options = action === 'upgrade' ? upgrade : {};
  let error;
  try { run(changing, {...options, action, root:'instance', signal}); }
  catch (reason) { error = reason; }
  check(moved && error && !error.published);
  if (action === 'rollback') renameSync('moved-payload', moved);
  else rmSync('moved-payload', {recursive:true});
  check(request('health').current === selected && request('status').pending === null);
}
check(once('rollback').current === 'one' && request('health').previous === 'two');
console.log('transaction ok');
