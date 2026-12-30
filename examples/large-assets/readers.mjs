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

// Never pass a thrown object directly to JSON.stringify. A failed open may
// carry both an async close failure and its synchronous fallback in cause.
export function diagnostic(error) {
  const seen = new Set();
  const closeErrors = [], cleanupErrors = [], causes = [];
  let truncated = false;
  function field(value, key) {
    try { return value?.[key]; }
    catch { truncated = true; }
  }
  function text(value) {
    if (typeof value !== 'string') return undefined;
    if (value.length > 512) truncated = true;
    return value.slice(0, 512);
  }
  function message(value) {
    return text(field(value, 'message')) ?? text(value) ??
      (value !== null && typeof value === 'object' ? 'Unknown failure' : String(value));
  }
  function visit(value, list) {
    if (seen.has(value)) { truncated = true; return; }
    if (seen.size === 32) { truncated = true; return; }
    seen.add(value);
    if (list) list.push(message(value));
    const cause = field(value, 'cause');
    if (cause !== undefined) visit(cause, list ?? causes);
    const cleanup = field(value, 'cleanupError');
    if (cleanup !== undefined) visit(cleanup, cleanupErrors);
    const layers = field(value, 'cleanupErrors');
    if (Array.isArray(layers)) {
      if (layers.length > 32) truncated = true;
      for (let i = 0; i < Math.min(layers.length, 32); ++i) {
        const layer = field(layers, i);
        visit(field(layer, 'cause') ?? layer, cleanupErrors);
      }
    }
  }
  const failedClose = error instanceof CloseFailure;
  const primary = failedClose && Object.hasOwn(error, 'cause') ? error.cause : error;
  visit(primary);
  if (failedClose) {
    if (error.errors.length > 32) truncated = true;
    for (const failure of error.errors.slice(0, 32)) visit(failure, closeErrors);
  }
  const entry = field(primary, 'entry');
  return {
    reason:message(primary), code:text(field(primary, 'code')), entry:entry === null ? null : text(entry),
    causes:causes.length ? causes : undefined,
    cleanupErrors:cleanupErrors.length ? cleanupErrors : undefined,
    closeErrors:closeErrors.length ? closeErrors : undefined,
    truncated:truncated || undefined
  };
}
