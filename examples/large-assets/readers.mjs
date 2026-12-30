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
  const maxFailures = 32;
  const active = new Set();
  let visits = 0;
  let primary = error;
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
      (value !== null && (typeof value === 'object' || typeof value === 'function') ? 'Unknown failure' : text(String(value)));
  }
  function visitList(items, list, layer = false) {
    if (!Array.isArray(items)) return;
    if (items.length > maxFailures) truncated = true;
    for (let i = 0; i < Math.min(items.length, maxFailures); ++i) {
      const item = field(items, i);
      visit(layer ? field(item, 'cause') ?? item : item, list);
    }
  }
  function visit(value, list) {
    // Several operations may throw the same cancellation reason. Only a
    // reference on the current path denotes a cycle.
    if (active.has(value) || visits >= maxFailures) { truncated = true; return; }
    ++visits;
    active.add(value);
    try { describe(value, list); }
    finally { active.delete(value); }
  }
  function describe(value, list) {
    if (value instanceof CloseFailure) {
      // Inner operations finish before their enclosing reader scope closes.
      if (Object.hasOwn(value, 'cause')) {
        const cause = field(value, 'cause');
        if (!list) primary = cause;
        visit(cause, list);
      }
      visitList(field(value, 'errors'), closeErrors);
      return;
    }
    if (list) list.push(message(value));
    const cause = field(value, 'cause');
    if (cause !== undefined) visit(cause, list ?? causes);
    const cleanup = field(value, 'cleanupError');
    if (cleanup !== undefined) visit(cleanup, cleanupErrors);
    visitList(field(value, 'cleanupErrors'), cleanupErrors, true);
  }
  visit(error);
  const entry = field(primary, 'entry');
  return {
    reason:message(primary), code:text(field(primary, 'code')), entry:entry === null ? null : text(entry),
    causes:causes.length ? causes : undefined,
    cleanupErrors:cleanupErrors.length ? cleanupErrors : undefined,
    closeErrors:closeErrors.length ? closeErrors : undefined,
    truncated:truncated || undefined
  };
}
