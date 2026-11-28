import * as m from 'node:module';
const provided=['buffer','events','fs','module','os','path','path/posix','path/win32','perf_hooks','process','timers','timers/promises','url'];
if (JSON.stringify(m.builtinModules)!==JSON.stringify(provided)) throw new Error('truthful registered subset');
for (const key of ['default','Module','register','registerHooks']) {
  if (key in m) throw new Error('unimplemented export exists');
  try { m[key](); throw new Error('placeholder callable'); }
  catch (e) { if (!(e instanceof TypeError) || e.code !== undefined) throw e; }
}
if (globalThis.__qaplet_npm_fallback) throw new Error('npm substituted for known unprovided builtin');
for (const value of ['crypto','node:crypto','fs/promises','node:fs/promises','node:test','node:test/reporters','node:sqlite','node:sea','node:unknown-builtin']) {
  if (m.isBuiltin(value)) throw new Error('unprovided identity claimed');
  try { await import(value); throw new Error('unprovided module loaded'); }
  catch (e) { if (e.code !== 'ERR_QAPLET_UNSUPPORTED' || !(e instanceof TypeError)) throw e; }
}
