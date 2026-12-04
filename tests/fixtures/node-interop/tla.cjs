function assert(value) { if (!value) throw new Error('whole static graph TLA contract'); }
function rejected(name) {
  let error;
  try { require(name); } catch (value) { error = value; }
  assert(error instanceof Error && error.code === 'ERR_REQUIRE_ASYNC_MODULE');
  assert(error.errno === undefined && error.syscall === undefined);
}
globalThis.interopTrace = [];
rejected('./tla-root.mjs');
rejected('./tla-root.mjs');
rejected('./tla-async.mjs');
assert(globalThis.interopTrace.length === 0);
import('./tla-root.mjs').then(() => {
  assert(globalThis.interopTrace.join(',') === 'side,async-before,async-after,root');
  rejected('./tla-root.mjs');
  rejected('./tla-async.mjs');
  assert(globalThis.interopTrace.join(',') === 'side,async-before,async-after,root');
});
