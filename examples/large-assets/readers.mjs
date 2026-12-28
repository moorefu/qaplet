// SPDX-License-Identifier: MIT
// One failure must not skip another close, even when close throws before
// returning a promise. Preserve a rejected operation separately from cleanup.
class CloseFailure extends AggregateError {}

export async function withReaders(opened, operation) {
  let result, primary, failed = false;
  try { result = await operation(); }
  catch (error) { failed = true; primary = error; }
  const errors = [];
  for (const reader of opened) {
    try { await reader.close(); }
    catch (error) { errors.push(error); }
  }
  if (errors.length)
    throw new CloseFailure(errors, 'Resource close failed', failed ? {cause:primary} : {});
  if (failed) throw primary;
  return result;
}

export function diagnostic(error) {
  const cleanup = error instanceof CloseFailure;
  const primary = cleanup && Object.hasOwn(error, 'cause') ? error.cause : error;
  const message = e => e?.message ?? String(e);
  return {
    reason:message(primary), code:primary?.code, entry:primary?.entry,
    closeErrors:cleanup ? error.errors.map(message) : undefined
  };
}
