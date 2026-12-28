// SPDX-License-Identifier: MIT
import {lockSync, syncDirectorySync, replaceSync, chmodSync, symlinkSync, readlinkSync,
        mkdtempSync, copyFileSync, cpSync, openResource} from 'qaplet:fs';
import {mkdirSync, writeFileSync, readFileSync, existsSync, lstatSync, rmSync} from 'node:fs';

function check(value, message) {
  if (!value) throw Error(message);
}
function throws(code, action) {
  try { action(); } catch (error) {
    if (error.code === code) return;
    throw error;
  }
  throw Error('Expected ' + code);
}

try {
  await openResource({}, 'data');
  throw Error('Expected a trusted resource index');
} catch (error) {
  check(error.code === 'ERR_QAPLET_RESOURCE_INDEX', 'resource index');
}

const root = mkdtempSync('qaplet-fs-');
try {
  const name = root + '/lock';
  const held = lockSync(name);
  try {
    throws('EBUSY', () => lockSync(name));
  } finally { held.close(); }
  held.close();
  check(existsSync(name), 'persistent lock file');
  lockSync(name).close();

  const source = root + '/stage';
  const dest = root + '/live';
  writeFileSync(source, 'next');
  writeFileSync(dest, 'old');
  throws('ENOENT', () => replaceSync(root + '/missing', dest));
  check(readFileSync(dest, 'utf8') === 'old', 'failed publication');
  replaceSync(source, dest);
  check(!existsSync(source) && readFileSync(dest, 'utf8') === 'next', 'replace');
  throws('EISDIR', () => replaceSync(root, dest));
  if (process.platform === 'win32') {
    throws('ENOTSUP', () => syncDirectorySync(root));
  } else {
    syncDirectorySync(root);
    throws('ENOTDIR', () => syncDirectorySync(dest));
  }
  throws('ERR_INVALID_ARG_VALUE', () => lockSync(dest + '\0'));
  throws('ERR_OUT_OF_RANGE', () => chmodSync(dest, 0o1000));
  for (const url of ['qjb:/app/data', 'QaPlEt:/app/data']) {
    for (const action of [
      () => lockSync(url), () => syncDirectorySync(url), () => replaceSync(dest, url),
      () => replaceSync(url, dest), () => chmodSync(url, 0o600), () => mkdtempSync(url),
      () => symlinkSync(url, source), () => symlinkSync(dest, url), () => readlinkSync(url),
      () => copyFileSync(url, dest), () => cpSync(dest, url)
    ]) throws('EROFS', action);
  }

  const tree = mkdtempSync(root + '/tree-');
  check(tree.startsWith(root + '/tree-') && lstatSync(tree).isDirectory(), 'temp directory');
  mkdirSync(tree + '/bin');
  const file = tree + '/bin/data';
  const bytes = new Uint8Array(131079);
  bytes[0] = 1;
  bytes[65536] = 2;
  bytes[131078] = 3;
  writeFileSync(file, bytes);
  chmodSync(file, 0o755);
  copyFileSync(file, dest);
  check(readFileSync(dest)[65536] === 2, 'overwrite copy');
  throws('EINVAL', () => copyFileSync(file, file));
  if (process.platform === 'win32') {
    // File symlinks require Windows developer mode or a host privilege.
    try {
      symlinkSync('live', root + '/link');
      check(readlinkSync(root + '/link') === 'live', 'Windows file link');
    } catch (error) {
      if (error.code !== 'EPERM' || existsSync(root + '/link')) throw error;
    }
  } else {
    check((lstatSync(file).mode & 0o777) === 0o755, 'file permissions');
    symlinkSync('bin/data', tree + '/link');
    check(readlinkSync(tree + '/link') === 'bin/data', 'literal link');
    throws('EINVAL', () => copyFileSync(tree + '/link', source));
  }
  const copy = root + '/copy';
  throws('ERR_INVALID_ARG_TYPE', () => cpSync(tree, copy, {recursive: 1}));
  throws('EISDIR', () => cpSync(tree, copy));
  throws('EINVAL', () => cpSync(tree, tree + '/nested', {recursive: true}));
  cpSync(tree, copy, {recursive: true});
  throws('EEXIST', () => cpSync(tree, copy, {recursive: true}));
  const result = readFileSync(copy + '/bin/data');
  check(result.length === bytes.length && result[0] === 1 && result[131078] === 3, 'chunked copy');
  if (process.platform !== 'win32') {
    check(readlinkSync(copy + '/link') === 'bin/data', 'copied link');
    check((lstatSync(copy + '/bin/data').mode & 0o777) === 0o755, 'copied permissions');
  }
} finally {
  rmSync(root, {recursive: true, force: true});
}
