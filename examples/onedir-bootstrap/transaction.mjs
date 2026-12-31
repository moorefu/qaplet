// SPDX-License-Identifier: MIT
import process from 'node:process';
import { lstatSync, readdirSync, rmSync } from 'node:fs';
import { mkdtempSync } from 'qaplet:fs';
import { extractSync } from 'qaplet:archive';
import { component, publish, withJournal } from './journal.mjs';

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

function payload(root, record) {
  const slot = root + '/' + record.slot;
  if (!lstatSync(slot).isDirectory() || !lstatSync(slot + '/payload').isDirectory()) {
    throw new Error('Invalid version directory');
  }
  return slot + '/payload';
}

function verifyCommitted(profile, root, state) {
  const committed = state.history[0];
  if (committed) {
    try {
      const release = profile.releases.find(r => r.version === committed.version);
      profile.health(profile.path(payload(root, committed)), release);
    } catch {
      throw new Error('MANUAL_REPAIR_REQUIRED: committed version failed health check');
    }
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

function activate(profile, state, request) {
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
  publish(root, { ...state, pending: version });
  let fresh;
  const added = [];
  function unpack(input, name, options) {
    verifyDirectory(fresh);
    const path = fresh.path + '/' + name;
    // Keep the layer's cancellation policy when adding a transaction signal.
    const local = options?.signal;
    const combined = signal && local ? {get aborted() { return signal.aborted || local.aborted; }} : signal;
    const result = extractSync(input, path, combined ? {...options, signal:combined} : options);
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
        component(layer.name);
        layer.check(unpack(layer.reader, layer.name, layer.options));
      }
      record = { version, slot: fresh.path.slice(root.length + 1), entries, bytes, sha256 };
    }
    checkCancelled();
    profile.health(profile.path(payload(root, record)), release);
    if (rejectHealth) throw new Error('Simulated health rejection');
    if (fresh) {
      verifyDirectory(fresh);
      for (const owner of added) verifyDirectory(owner);
    }
    // The commit is synchronous. Once publication starts, report its real result.
    checkCancelled();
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
      repair.cause = error;
      repair.cleanupErrors = cleanupErrors;
      throw repair;
    }
    attempt(root, () => publish(root, state));
    if (cleanupErrors.length) {
      try { Object.defineProperty(error, 'cleanupErrors', { value: cleanupErrors }); }
      catch {
        const failure = new Error('Activation and cleanup failed', { cause: error });
        failure.cleanupErrors = cleanupErrors;
        throw failure;
      }
    }
    throw error;
  }
  if (interrupt) throw new Error('Simulated interruption before commit');
  state.history = [record, ...state.history.filter(r => r.version !== version)];
  publish(root, state);
}

export function run(profile, request) {
  const { root, action, archive } = request;
  component(root);
  if (!profile.releases.every(r => r.sha256)) throw new Error('Unsupported host');
  if (action === 'install' || action === 'upgrade') {
    if (!profile.releases.some(r => r.version === request.version)) {
      throw new Error('Unknown release');
    }
    if (typeof archive === 'string') checkArchive(archive);
    else if (!archive) throw new Error('Expected an archive');
  }
  return withJournal(root, action, profile, (state, readOnly) => {
    const recovered = !readOnly && state.pending !== null;
    if (recovered) {
      // Check the committed selection under the same lock before clearing intent.
      verifyCommitted(profile, root, state);
      state.pending = null;
      publish(root, state);
    }
    if (['install', 'upgrade', 'switch', 'rollback'].includes(action)) {
      activate(profile, state, request);
    }
    const [current, previous] = state.history;
    const path = current ? profile.path(payload(root, current)) : null;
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
