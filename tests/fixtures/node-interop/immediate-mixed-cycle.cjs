globalThis.interopTrace = [];
let caught;
try { require('./immediate-mixed-a.cjs'); } catch (error) { caught = error; }
if (!(caught instanceof Error) || caught.code !== 'ERR_REQUIRE_CYCLE_MODULE')
  throw new Error('a synchronous module back edge to active CJS must reject');
if (globalThis.interopTrace.includes('esm-body'))
  throw new Error('the rejected ESM module body ran');
