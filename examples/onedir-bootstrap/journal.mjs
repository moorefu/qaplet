// SPDX-License-Identifier: MIT
import {
  closeSync, fsyncSync, lstatSync, openSync, readFileSync, renameSync, rmSync, writeFileSync
} from 'node:fs';
import process from 'node:process';
import { lockSync, mkdtempSync, replaceSync, syncDirectorySync } from 'qaplet:fs';

const owner = 'Qaplet offline bootstrap v1\n';

export function component(name) {
  if (typeof name !== 'string' || !/^[a-z0-9][a-z0-9._-]{0,126}$/i.test(name) || name.endsWith('.') ||
      /^(con|prn|aux|nul|com[0-9]|lpt[0-9])(\.|$)/i.test(name)) {
    throw new Error('Expected a portable relative name');
  }
}

function sync(path) {
  if (process.platform !== 'win32') syncDirectorySync(path);
}

// A profile callback can throw any value. Recognize our post-replace errors
// without reading properties on the value that escaped from the callback.
const publishedErrors = new WeakSet();
function afterReplace(error) {
  publishedErrors.add(error);
  return Object.assign(error, {code:'ERR_AFTER_REPLACE', published:true});
}

// Keep a trusted copy for reporting. Never enumerate an application-supplied
// cleanupErrors array or invoke getters on a thrown object.
const failureDetails = new WeakMap();
export function withFailures(primary, failures, repair) {
  // Keep the activation as the primary cause. A failed verification has
  // its own cause chain, independent of any subsequent cleanup failures.
  let error = repair ? new AggregateError([primary, repair], repair.message, {cause:primary}) : primary;
  if (Error.isError(error)) {
    try { Object.defineProperty(error, 'cleanupErrors', {value:failures}); }
    catch { error = undefined; }
  } else error = undefined;
  if (!error) {
    error = new Error('Activation and cleanup failed', {cause:primary});
    error.cleanupErrors = failures;
  }
  failureDetails.set(error, {
    verification: repair ? [repair.cause] : [],
    cleanup: failures.map(item => item.cause)
  });
  return error;
}

export function describeFailure(error) {
  const parts = [], seen = new Set();
  function visit(value, label) {
    if (parts.length >= 16 || seen.has(value)) return;
    seen.add(value);
    const native = Error.isError(value);
    const message = native ? Object.getOwnPropertyDescriptor(value, 'message')?.value : value;
    const text = typeof message === 'string' ? message.slice(0, 512).replace(/[\x00-\x1f\x7f]/g, ' ') : 'Unknown failure';
    const status = publishedErrors.has(value) ? 'ERR_AFTER_REPLACE published=true ' : '';
    parts.push(label + status + text);
    if (!native) return;
    const cause = Object.getOwnPropertyDescriptor(value, 'cause');
    if (cause && Object.hasOwn(cause, 'value')) visit(cause.value, 'cause: ');
    const details = failureDetails.get(value);
    if (!details) return;
    for (const fault of details.verification) visit(fault, 'verification: ');
    for (const fault of details.cleanup) visit(fault, 'cleanup: ');
  }
  visit(error, '');
  return parts.join(' | ');
}

function combined(primary, cleanup) {
  const error = new AggregateError([primary, cleanup], 'Operation and cleanup failed', {cause:primary});
  withFailures(error, [{cause:cleanup}]);
  return publishedErrors.has(primary) ? afterReplace(error) : error;
}

function withCleanup(operation, cleanup, didPublish) {
  let failed = false, primary;
  try { return operation(); }
  catch (error) {
    failed = true;
    primary = error;
    throw error;
  } finally {
    try { cleanup(); }
    catch (error) {
      if (failed) throw combined(primary, error);
      if (didPublish?.()) throw afterReplace(new Error('State replaced, lock cleanup failed', {cause:error}));
      throw error;
    }
  }
}

function writeNew(path, data) {
  const fd = openSync(path, 'wx', 0o600);
  withCleanup(() => {
    writeFileSync(fd, data);
    fsyncSync(fd);
  }, () => closeSync(fd));
}

function initialize(root, profile) {
  // Publish a fully initialized, nonempty root. Racing installers cannot
  // rename another nonempty root over it. Never adopt an existing directory.
  const state = { format: 1, profile: profile.id, history: [], pending: null };
  const temp = mkdtempSync('init-');
  try {
    profile.initialize(temp);
    writeNew(temp + '/owner', owner);
    writeNew(temp + '/lock', '');
    writeNew(temp + '/state.json', JSON.stringify(state));
    sync(temp);
    renameSync(temp, root);
  } catch (error) {
    try { rmSync(temp, {recursive:true}); }
    catch (cleanup) { throw combined(error, cleanup); }
    throw error;
  }
  sync('.');
}

function read(root, profile) {
  const path = root + '/state.json';
  const info = lstatSync(path);
  if (!info.isFile() || info.size > 16384) throw new Error('Invalid journal file');
  const state = JSON.parse(readFileSync(path, 'utf8'));
  if (state?.format !== 1 || state.profile !== profile.id || !Array.isArray(state.history) ||
      Object.keys(state).length !== 4 || state.history.length > profile.releases.length ||
      (state.pending !== null && !profile.releases.some(r => r.version === state.pending))) {
    throw new Error('Invalid bootstrap journal');
  }
  const versions = new Set();
  const slots = new Set();
  for (const record of state.history) {
    const { version, slot, sha256, entries, bytes } = record;
    const release = profile.releases.find(r => r.version === version);
    if (!release || !release.sha256 || release.sha256 !== sha256 ||
        Object.keys(record).length !== 5 || versions.has(version) ||
        typeof slot !== 'string' || !/^v-[a-zA-Z0-9_-]{6}$/.test(slot) ||
        slots.has(slot.toLowerCase()) || !Number.isSafeInteger(entries) || entries <= 0 ||
        !Number.isSafeInteger(bytes) || bytes <= 0) {
      throw new Error('Invalid installed version');
    }
    versions.add(version);
    slots.add(slot.toLowerCase());
  }
  return state;
}

// Caller owns the stable private directory and serializes writers. Create
// the temporary file under it so replacement never needs a copy fallback.
export function writeAtomicSync(root, name, data) {
  component(name);
  const temp = mkdtempSync(root + '/write-');
  const path = temp + '/new';
  let published = false;
  try {
    withCleanup(() => {
      writeNew(path, data);
      replaceSync(path, root + '/' + name);
      published = true;
      sync(root);
    }, () => rmSync(temp, { recursive:true }));
  } catch (cause) {
    if (!published) throw cause;
    // Do not retry the activation or discard a version already selected.
    throw afterReplace(new Error('File replaced, check durability and cleanup', {cause}));
  }
}

export function publish(root, state) {
  writeAtomicSync(root, 'state.json', JSON.stringify(state));
}

export function withJournal(root, action, profile, operation) {
  const readOnly = action === 'status' || action === 'health';
  const info = lstatSync(root, { throwIfNoEntry: false });
  if (!info && action === 'install') initialize(root, profile);
  else if (!info?.isDirectory()) throw new Error('Expected a private bootstrap root');
  const lock = root + '/lock';
  const identity = root + '/owner';
  // The first local format-1 prototype kept its marker in the lock.
  const separate = lstatSync(identity, {throwIfNoEntry:false});
  const marker = separate ?? lstatSync(lock);
  if (!marker.isFile() || marker.size !== owner.length || readFileSync(separate ? identity : lock, 'utf8') !== owner) {
    throw new Error('Unrecognized bootstrap root');
  }
  if (!lstatSync(lock).isFile()) throw new Error('Invalid lock');
  // Track actual state writes, not the action name. A recover with no
  // pending intent and a read-only query have nothing to publish.
  let published = false;
  function save(next) {
    publish(root, next);
    published = true;
  }
  const handle = lockSync(lock);
  return withCleanup(() => {
    const state = read(root, profile);
    if (!readOnly && !separate && !lstatSync(identity, {throwIfNoEntry:false})) {
      writeAtomicSync(root, 'owner', owner);
    }
    return operation(state, readOnly, save);
  }, () => handle.close(), () => published);
}
