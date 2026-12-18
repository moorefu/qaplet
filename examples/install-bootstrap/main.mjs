// SPDX-License-Identifier: MIT
// Extract a trusted, package-local payload into a *new* directory under
// a private working directory. No downloads, subprocesses or runtime hooks.
import { mkdirSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { URL } from 'node:url';
import process from 'node:process';

function component(name) {
  if (!/^[a-z0-9][a-z0-9._-]{0,62}$/i.test(name) || name.endsWith('.') ||
      /^(con|prn|aux|nul|com[0-9]|lpt[0-9])(\.|$)/i.test(name)) {
    throw new Error('Unsupported path component');
  }
  return name;
}

function extract(source, output) {
  let files = 0;
  for (const item of readdirSync(source, { withFileTypes: true })) {
    const name = component(item.name);
    const path = output + '/' + name;
    if (item.isDirectory()) {
      mkdirSync(path, { mode: 0o700 });
      files += extract(new URL(name + '/', source), path);
    } else if (item.isFile()) {
      writeFileSync(path, readFileSync(new URL(name, source)), { flag: 'wx', mode: 0o600 });
      ++files;
    } else {
      throw new Error('Only regular files and directories are supported');
    }
  }
  return files;
}

function install(target) {
  component(target);
  // Never clean up a target that mkdir did not create for this invocation.
  mkdirSync(target, { mode: 0o700 });
  try {
    return extract(new URL('./assets/', import.meta.url), target);
  } catch (failure) {
    try { rmSync(target, { recursive: true }); }
    catch { console.error('Cleanup incomplete. Inspect ' + target); }
    throw failure;
  }
}

if (process.argv.length !== 3) {
  console.error('Usage: install.com NEW_DIRECTORY_NAME');
  process.exitCode = 2;
} else {
  try {
    const files = install(process.argv[2]);
    console.log('Installed ' + files + ' files');
  } catch (failure) {
    console.error('Install failed: ' + (failure.code || failure.message));
    process.exitCode = 1;
  }
}
