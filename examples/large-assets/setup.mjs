// SPDX-License-Identifier: MIT
import {rmSync} from 'node:fs';
import process from 'node:process';
import {mkdtempSync, openResource} from 'qaplet:fs';
import {salt} from './salt.mjs';
import {run} from './transaction.mjs';
import index from './index.mjs';
import {writeNew} from './output.mjs';

async function bootstrap(args) {
  const positional = args[0] === '--positional';
  if (positional) args.shift();
  const [action, root] = args;
  if (args.length !== 2 || !['install', 'health', 'status', 'recover'].includes(action))
    throw new Error('Usage: setup.com [--positional] (install|health|status|recover) ROOT');
  if (action !== 'install') return run(salt, {action, root});

  const release = salt.releases.find(item => item.version === '3006.23');
  const key = process.platform + '-' + process.arch;
  const source = await openResource(index, key, {positional});
  let stage;
  try {
    const suffix = process.platform === 'win32' ? '.zip' : '.tar.xz';
    let archive;
    try {
      if (!release?.sha256 || source.info.sha256 !== release.sha256)
        throw new Error('Unrecognized Salt archive');
      stage = mkdtempSync('archive-');
      archive = stage + '/salt' + suffix;
      await writeNew(archive, source.stream(), release.sha256);
    } finally {
      await source.close();
    }
    return run(salt, {action, root, archive, version: release.version});
  } finally {
    if (stage) rmSync(stage, {recursive: true});
  }
}

try { console.log(JSON.stringify(await bootstrap(process.argv.slice(2)))); }
catch (error) { console.error(error.message); process.exitCode = 1; }
