// SPDX-License-Identifier: MIT
import process from 'node:process';
import { lstatSync, rmSync } from 'node:fs';
import { mkdtempSync } from 'qaplet:fs';
import { extractSync } from 'qaplet:archive';
import { publish, withJournal } from './journal.mjs';

function component(name) {
  if (!/^[a-z0-9][a-z0-9._-]{0,126}$/i.test(name) || name.endsWith('.') ||
      /^(con|prn|aux|nul|com[0-9]|lpt[0-9])(\.|$)/i.test(name)) {
    throw new Error('Expected a portable relative name');
  }
}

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

  publish(root, { ...state, pending: version });
  let fresh;
  const added = [];
  try {
    if (archive) {
      fresh = mkdtempSync(root + '/v-');
      const { entries, bytes, sha256 } = extractSync(archive, fresh + '/payload', {
        sha256: release.sha256,
        allowSymlinks: release.allowSymlinks === true,
        onEntry: profile.onEntry
      });
      // Optional, separately authenticated components live beside the
      // primary payload. Nothing is made active until all pass health.
      for (const layer of request.layers ?? []) {
        component(layer.name);
        const path = fresh + '/' + layer.name;
        const result = extractSync(layer.reader, path, layer.options);
        added.push(path);
        layer.check(result);
      }
      record = { version, slot: fresh.slice(root.length + 1), entries, bytes, sha256 };
    }
    profile.health(profile.path(payload(root, record)), release);
    if (rejectHealth) throw new Error('Simulated health rejection');
  } catch (error) {
    // This invocation still owns the unpublished directory. Never clean
    // up a reused version during a failed switch or rollback.
    for (const path of added) rmSync(path, {recursive:true});
    if (fresh) rmSync(fresh, { recursive: true });
    verifyCommitted(profile, root, state);
    publish(root, state);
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
