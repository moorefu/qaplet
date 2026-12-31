// SPDX-License-Identifier: MIT
import process from 'node:process';
import { lstatSync, readdirSync, rmSync } from 'node:fs';
import { mkdtempSync } from 'qaplet:fs';
import { extractSync } from 'qaplet:archive';
import { component, withFailures, withJournal } from './journal.mjs';

function checkArchive(path) {
  const parts = path.split('/');
  let parent = '';
  for (const name of parts) {
    component(name);
    parent = parent ? parent + '/' + name : name;
    const info = lstatSync(parent);
    if (parent === path ? !info.isFile() : !info.isDirectory()) {
      throw new Error('Expected a regular local archive');
    }
  }
}

function selection(root, record) {
  const slot = directory(root + '/' + record.slot);
  return { slot, payload:directory(slot.path + '/payload') };
}

function verifyCommitted(profile, root, state) {
  const committed = state.history[0];
  if (!committed) return null;
  try {
    const release = profile.releases.find(r => r.version === committed.version);
    const { slot, payload } = selection(root, committed);
    const path = profile.path(payload.path);
    profile.health(path, release);
    verifyDirectory(slot);
    verifyDirectory(payload);
    return path;
  } catch (cause) {
    throw new Error('MANUAL_REPAIR_REQUIRED: committed version failed health check', {cause});
  }
}

function directory(path) {
  const st = lstatSync(path);
  if (!st.isDirectory()) throw new Error('Expected a fresh directory');
  return { path, dev: st.dev, ino: st.ino };
}

function verifyDirectory(owner) {
  const current = directory(owner.path);
  if (owner.dev !== current.dev || owner.ino !== current.ino)
    throw new Error('Staging directory replaced');
}

// extractSync reads inherited options, except for its own-only policy
// and allowSymlinks. Forward only reads it performs, with the original
// receiver. A separate target also supports a frozen layer signal.
function withCancellation(options, signal) {
  if (!signal || options == null) return options;
  return new Proxy({}, {
    get(_, key) {
      const value = options[key];
      if (key !== 'signal') return value;
      return value ? {get aborted() { return signal.aborted || value.aborted; }} : signal;
    },
    getOwnPropertyDescriptor(_, key) {
      if (Object.hasOwn(options, key)) return {configurable:true};
    }
  });
}

function activate(profile, state, request, save) {
  const { root, action, archive, interrupt, rejectHealth } = request;
  const [current, previous] = state.history;
  if (action === 'rollback' && !previous) throw new Error('No previous version');
  const version = action === 'rollback' ? previous?.version : request.version;
  const release = profile.releases.find(r => r.version === version);
  if (!release?.sha256) throw new Error('No matching release');
  if (action === 'install' && current) throw new Error('Already installed');
  if (action !== 'install' && !current) throw new Error('Install first');
  if (action === 'upgrade' && profile.releases.indexOf(release) <=
      profile.releases.findIndex(r => r.version === current.version)) {
    throw new Error('Expected a newer release');
  }
  let record = state.history.find(r => r.version === version);
  if (!archive && !record) throw new Error('Version is not installed');
  if (current?.version === version) throw new Error('Already active');

  const { signal } = request;
  function checkCancelled() {
    if (signal?.aborted) {
      throw Object.assign(new Error('Activation cancelled'), {name:'AbortError', code:'ABORT_ERR'});
    }
  }
  checkCancelled();
  save({ ...state, pending: version });
  let fresh, selectedPath;
  const added = [];
  function unpack(input, name, options) {
    verifyDirectory(fresh);
    const path = fresh.path + '/' + name;
    const result = extractSync(input, path, withCancellation(options, signal));
    // On failure the extractor alone owns its partial output. Never adopt
    // a path left by a failed extraction, including a failed first stat.
    verifyDirectory(fresh);
    added.push(directory(path));
    return result;
  }
  try {
    if (archive) {
      fresh = directory(mkdtempSync(root + '/v-'));
      const { entries, bytes, sha256 } = unpack(archive, 'payload', {
        sha256: release.sha256,
        allowSymlinks: release.allowSymlinks === true,
        onEntry: profile.onEntry
      });
      // Optional, separately authenticated components live beside the
      // primary payload. Nothing is made active until all pass health.
      for (const layer of request.layers ?? []) {
        const name = layer.name;
        component(name);
        layer.check(unpack(layer.reader, name, layer.options));
      }
      record = { version, slot: fresh.path.slice(root.length + 1), entries, bytes, sha256 };
    }
    checkCancelled();
    const { slot, payload } = selection(root, record);
    selectedPath = profile.path(payload.path);
    profile.health(selectedPath, release);
    if (rejectHealth) throw new Error('Simulated health rejection');
    // A cancellation getter can run application code. Recheck ownership
    // after the last callback, also for an already installed rollback.
    checkCancelled();
    if (fresh) {
      verifyDirectory(fresh);
      for (const owner of added) verifyDirectory(owner);
    } else {
      verifyDirectory(slot);
      verifyDirectory(payload);
    }
  } catch (error) {
    const cleanupErrors = [];
    function attempt(path, operation) {
      try { operation(); }
      catch (cause) { cleanupErrors.push({ path, cause }); }
    }
    // Only completed, identified layers are ours. The private staging
    // parent may contain a failed layer or another unrecognized entry.
    for (const owner of added) attempt(owner.path, () => {
      verifyDirectory(fresh);
      verifyDirectory(owner);
      rmSync(owner.path, { recursive: true });
    });
    if (fresh) attempt(fresh.path, () => {
      verifyDirectory(fresh);
      if (readdirSync(fresh.path).length) throw new Error('Staging residue retained');
      verifyDirectory(fresh);
      rmSync(fresh.path, { recursive: true });
    });
    // A cleanup fault must not strand an otherwise healthy selection.
    // Keep intent pending if health verification itself fails.
    try { verifyCommitted(profile, root, state); }
    catch (repair) {
      throw withFailures(error, cleanupErrors, repair);
    }
    attempt(root, () => save(state));
    if (cleanupErrors.length) throw withFailures(error, cleanupErrors);
    throw error;
  }
  if (interrupt) throw new Error('Simulated interruption before commit');
  state.history = [record, ...state.history.filter(r => r.version !== version)];
  save(state);
  return selectedPath;
}

export function run(profile, request) {
  const { root, action } = request;
  component(root);
  // Never re-read a caller's request after preflight or under the lock.
  // Keep live objects (readers and cancellation signals) by reference.
  const unpack = action === 'install' || action === 'upgrade';
  const activation = unpack || action === 'switch' || action === 'rollback' ? {
    root, action, version: action === 'rollback' ? undefined : request.version,
    archive: unpack ? request.archive : undefined, layers: unpack ? request.layers : undefined,
    signal: request.signal, interrupt: request.interrupt, rejectHealth: request.rejectHealth
  } : null;
  if (!profile.releases.every(r => r.sha256)) throw new Error('Unsupported host');
  if (unpack) {
    const { version, archive } = activation;
    if (!profile.releases.some(r => r.version === version)) {
      throw new Error('Unknown release');
    }
    if (typeof archive === 'string') checkArchive(archive);
    else if (!archive) throw new Error('Expected an archive');
  }
  return withJournal(root, action, profile, (state, readOnly, save) => {
    let path = null;
    const recovered = !readOnly && state.pending !== null;
    if (recovered) {
      // Check the committed selection under the same lock before clearing intent.
      path = verifyCommitted(profile, root, state);
      state.pending = null;
      save(state);
    }
    if (activation) {
      path = activate(profile, state, activation, save);
    } else if (!recovered && state.history.length) {
      path = profile.path(selection(root, state.history[0]).payload.path);
    }
    const [current, previous] = state.history;
    if (action === 'health') {
      if (!current) throw new Error('Install first');
      profile.health(path, profile.releases.find(r => r.version === current.version));
    }
    return {
      action, recovered, pending: state.pending,
      durability: process.platform === 'win32' ? 'DIRECTORY_SYNC_ENOTSUP' : 'DIRECTORY_SYNC_SUPPORTED',
      current: current?.version ?? null, previous: previous?.version ?? null,
      path, installed: state.history
    };
  });
}
