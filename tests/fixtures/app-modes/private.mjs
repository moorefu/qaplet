// SPDX-License-Identifier: MIT
import childProcess, {spawn, ChildProcess} from 'node:child_process';
import {createDesktop} from 'qaplet:desktop';

if (spawn !== childProcess.spawn || ChildProcess !== childProcess.ChildProcess)
  throw new Error('inconsistent child process module');
for (const object of [childProcess, new ChildProcess(), ChildProcess.prototype, globalThis]) {
  for (const field of ['identify', 'setWindowIdentity', 'desktop_window']) {
    if (field in object) throw new Error('private desktop operation exposed');
  }
}
if ('desktop' in childProcess || 'api' in childProcess)
  throw new Error('child process factory leaked');
const session = await createDesktop({mode: 'headless'});
if (session.browser || session.mode !== 'headless') throw new Error('unexpected browser');
await session.close();
await session.done;
console.log('private desktop boundary OK');
