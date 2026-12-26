// SPDX-License-Identifier: MIT
// Opt-in fault probe. Use a real isolated browser and expect a failing entry.
// The external caller must verify the recorded PID, port and profile after exit.
import {createDesktop} from 'qaplet:desktop';
import {ChildProcess} from 'node:child_process';
import {existsSync} from 'node:fs';
import process from 'node:process';

const browserPath = process.argv.find(arg => arg.startsWith('--browser='))?.slice(10);
if (!browserPath) throw Error('Expected an explicit browser');
const premature = process.argv.includes('--early-close');
let child;
const once = ChildProcess.prototype.once;
if (premature) ChildProcess.prototype.once = function (...args) {
  child = this;
  return once.apply(this, args);
};
const session = await createDesktop({browserPath, required: true,
  html: '<!doctype html><title>Qaplet teardown probe</title>'});
console.log(JSON.stringify({address: session.address, browser: session.browser, premature}));
await new Promise(resolve => setTimeout(resolve, 2000));
if (premature) {
  ChildProcess.prototype.once = once;
  if (child?.pid !== session.browser.pid || child.exitCode !== null) throw Error('Expected live child');
  // Simulate a close notification without a reaped executor. The native
  // process owner still has the real handle and must stop it at teardown.
  child.kill = () => false;
  child.emit('close');
  let failure;
  try { await session.done; } catch (error) { failure = error; }
  if (failure?.code !== 'ERR_QAPLET_DESKTOP_BROWSER_EXIT' || !existsSync(session.browser.profile))
    throw Error('Missing live-child cleanup barrier: ' + failure);
  console.log(failure.code);
  await new Promise(resolve => setTimeout(resolve, 100));
}
throw Error('INTENTIONAL_DESKTOP_TEARDOWN');
