// SPDX-License-Identifier: MIT
import fs from 'node:fs';
import path from 'node:path';

// Launch from a private, trusted working directory. Never accept path components
// from the network. Only adopt a prior instance with a valid settings file.
const root = path.join(fs.realpathSync('.'), 'qaplet-console-data');
const file = path.join(root, 'settings.json');
const pending = path.join(root, 'settings.new');
const initial = {name: 'Local runtime', interval: 2};

export function valid(value) {
  return value !== null && typeof value === 'object' && !Array.isArray(value) &&
    Object.keys(value).length === 2 && Object.hasOwn(value, 'name') &&
    Object.hasOwn(value, 'interval') && [1, 2, 5].includes(value.interval) &&
    typeof value.name === 'string' && value.name === value.name.trim() &&
    /^[\p{L}\p{N} ._-]{1,32}$/u.test(value.name);
}

function directory() {
  const stat = fs.lstatSync(root);
  if (!stat.isDirectory() || fs.realpathSync(root) !== root)
    throw new Error('Unsafe console directory');
  return stat;
}

function create(target, value) {
  fs.writeFileSync(target, JSON.stringify(value) + '\n', {flag: 'wx', mode: 0o600});
}

if (!fs.lstatSync(root, {throwIfNoEntry: false})) {
  fs.mkdirSync(root, {mode: 0o700});
  directory();
  create(file, initial);
}
const owner = directory();

export function readSettings() {
  const current = directory();
  if (owner.dev !== current.dev || owner.ino !== current.ino)
    throw new Error('Console directory changed');
  const stat = fs.lstatSync(file);
  if (!stat.isFile() || stat.nlink !== 1 || stat.size > 512 || fs.realpathSync(file) !== file)
    throw new Error('Unsafe console file');
  const value = JSON.parse(fs.readFileSync(file, 'utf8'));
  if (!valid(value)) throw new Error('Invalid console settings');
  return value;
}

export function saveSettings(value) {
  if (!valid(value)) throw new Error('Invalid settings');
  readSettings();
  // A stale temporary file blocks a save. Never truncate or unlink a prior file.
  create(pending, value);
  fs.renameSync(pending, file);
}
