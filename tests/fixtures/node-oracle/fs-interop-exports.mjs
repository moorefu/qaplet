import fs, { open as callbackOpen } from 'node:fs';
import promises, { open as promiseOpen } from 'node:fs/promises';
import { createRequire, syncBuiltinESMExports } from 'node:module';

const require = createRequire(import.meta.url);
if (fs !== require('fs') || promises !== require('fs/promises') || fs.promises !== promises) {
  throw new Error('Filesystem flavors have different provider identities');
}

const callbackOriginal = callbackOpen;
const promiseOriginal = promiseOpen;
function callbackReplacement() {}
function promiseReplacement() {}
fs.open = callbackReplacement;
promises.open = promiseReplacement;
if (callbackOpen !== callbackOriginal || promiseOpen !== promiseOriginal) {
  throw new Error('Named exports changed before synchronization');
}
syncBuiltinESMExports();
if (callbackOpen !== callbackReplacement || promiseOpen !== promiseReplacement) {
  throw new Error('Named exports did not synchronize with their providers');
}
fs.open = callbackOriginal;
promises.open = promiseOriginal;
syncBuiltinESMExports();
if (callbackOpen !== callbackOriginal || promiseOpen !== promiseOriginal) {
  throw new Error('Named exports did not restore');
}
fs.writeFileSync('result.txt', 'filesystem provider identities and live named exports');
