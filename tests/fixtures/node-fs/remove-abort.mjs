import fs from 'node:fs';

fs.writeFileSync('untouched', 'seed');
const reason = {};
let before;
try { await fs.promises.rm('untouched', { signal: AbortSignal.abort(reason) }); }
catch (error) { before = error; }
if (before?.name !== 'AbortError' || before.code !== 'ABORT_ERR' || before.cause !== reason ||
    fs.readFileSync('untouched', 'utf8') !== 'seed') throw new Error('pre-aborted removal');

fs.writeFileSync('accepted', 'seed');
const controller = new AbortController();
let calls = 0;
const completion = new Promise(resolve => fs.rm('accepted', { signal: controller.signal }, error => {
  ++calls;
  resolve(error);
}));
controller.abort(reason);
const after = await completion;
if (after?.name !== 'AbortError' || after.code !== 'ABORT_ERR' || after.cause !== reason) throw new Error('accepted cancellation');
await new Promise(resolve => setImmediate(resolve));
if (calls !== 1) throw new Error('cancellation settled twice');

// Cancellation can settle while an already-started unlink is still completing.
// Observe by opening once so removal cannot race an earlier existence check.
try {
  if (fs.readFileSync('accepted', 'utf8') !== 'seed') throw new Error('unexpected file content');
} catch (error) {
  if (error?.code !== 'ENOENT' || error.syscall !== 'open') throw error;
}
