// SPDX-License-Identifier: MIT
import process from 'node:process';
import { describeFailure } from './journal.mjs';
import { run } from './transaction.mjs';
import { salt } from './salt.mjs';

function parse(args) {
  const test = args.at(-1);
  const interrupt = test === '--interrupt';
  const rejectHealth = test === '--reject-health';
  if (interrupt || rejectHealth) args.pop();
  const [action, root, version, archive] = args;
  const arity = { __proto__: null, install: 4, upgrade: 4, switch: 3, rollback: 2,
                  status: 2, health: 2, recover: 2 };
  if (args.length !== arity[action] ||
      ((interrupt || rejectHealth) && ['status', 'health', 'recover'].includes(action))) {
    throw new Error('Expected (install|upgrade) ROOT VERSION ARCHIVE, switch ROOT VERSION, ' +
                    'or (rollback|status|health|recover) ROOT');
  }
  return { action, root, version, archive, interrupt, rejectHealth };
}

try {
  console.log(JSON.stringify(run(salt, parse(process.argv.slice(2)))));
} catch (error) {
  console.error('Bootstrap failed: ' + describeFailure(error));
  process.exitCode = 1;
}
