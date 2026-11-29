// SPDX-License-Identifier: MIT
import { observe } from 'host:clack';
import { launch } from './entry.mjs';
import { configure } from './wizard.mjs';

if (process.argv[3] === 'host-exit') {
  void configure(process.argv[2]);
  await new Promise((resolve) => setTimeout(resolve, 50));
  observe(2);
  try {
    process.exit(17);
  } finally {
    // A resumed JS continuation would exhaust the active execution budget.
    for (;;) {}
  }
} else {
  await launch(observe);
}
