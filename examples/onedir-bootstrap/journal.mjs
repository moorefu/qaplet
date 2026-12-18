// SPDX-License-Identifier: MIT
import {
  closeSync, fsyncSync, lstatSync, openSync, readFileSync, renameSync, rmSync, writeFileSync
} from 'node:fs';
import process from 'node:process';
import { lockSync, mkdtempSync, replaceSync, syncDirectorySync } from 'qaplet:fs';

const owner = 'Qaplet offline bootstrap v1\n';

function sync(path) {
  if (process.platform !== 'win32') syncDirectorySync(path);
}

function writeNew(path, data) {
  const fd = openSync(path, 'wx', 0o600);
  try {
    writeFileSync(fd, data);
    fsyncSync(fd);
  } finally {
    closeSync(fd);
  }
}

function initialize(root, profile) {
  // Publish a fully initialized, nonempty root. Racing installers cannot
  // rename another nonempty root over it. Never adopt an existing directory.
  const temp = mkdtempSync('init-');
  const state = { format: 1, profile: profile.id, history: [], pending: null };
  try {
    profile.initialize(temp);
    writeNew(temp + '/owner', owner);
    writeNew(temp + '/lock', '');
    writeNew(temp + '/state.json', JSON.stringify(state));
    sync(temp);
    renameSync(temp, root);
  } catch (error) {
    rmSync(temp, {recursive:true});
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

export function publish(root, state) {
  const temp = mkdtempSync(root + '/write-');
  try {
    writeNew(temp + '/state', JSON.stringify(state));
    replaceSync(temp + '/state', root + '/state.json');
    // A failure here can occur after publication. Never delete a candidate
    // or restore the old record on an ambiguous commit.
    sync(root);
  } finally {
    rmSync(temp, { recursive: true });
  }
}

export function withJournal(root, create, profile, operation) {
  const info = lstatSync(root, { throwIfNoEntry: false });
  if (!info && create) initialize(root, profile);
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
  const handle = lockSync(lock);
  try {
    const state = read(root, profile);
    if (!separate && !lstatSync(identity, {throwIfNoEntry:false})) {
      const temp = mkdtempSync(root + '/write-');
      try {
        writeNew(temp + '/owner', owner);
        replaceSync(temp + '/owner', identity);
        sync(root);
      } finally {
        rmSync(temp, { recursive:true });
      }
    }
    // Only committed history is authoritative. Recovery never walks or
    // deletes a directory inferred from persisted data or a filename pattern.
    const recovered = state.pending !== null;
    if (recovered) {
      state.pending = null;
      publish(root, state);
    }
    return operation(state, recovered);
  } finally {
    handle.close();
  }
}
