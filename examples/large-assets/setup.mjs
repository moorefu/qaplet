// SPDX-License-Identifier: MIT
import process from 'node:process';
import {openResource} from 'qaplet:fs';
import {salt} from './salt.mjs';
import {run} from './transaction.mjs';
import {withReaders, diagnostic} from './readers.mjs';
import index from './index.mjs';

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
  return withReaders([source], () => {
    if (!release?.sha256 || source.info.sha256 !== release.sha256)
      throw new Error('Unrecognized Salt archive');
    return run(salt, {action, root, archive: source, version: release.version});
  });
}

try { console.log(JSON.stringify(await bootstrap(process.argv.slice(2)))); }
catch (error) {
  const {reason, causes, closeErrors, cleanupErrors, truncated} = diagnostic(error);
  console.error(reason);
  for (const message of causes ?? []) console.error('Caused by', message);
  for (const message of cleanupErrors ?? []) console.error('Cleanup failed', message);
  for (const message of closeErrors ?? []) console.error('Reader close failed', message);
  if (truncated) console.error('Additional diagnostics omitted');
  process.exitCode = 1;
}
