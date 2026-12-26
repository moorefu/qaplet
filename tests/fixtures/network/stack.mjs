// SPDX-License-Identifier: MIT
// Public capture only. QuickJS does not expose structured frames on new Error().
function check(value, message) {
  if (!value) throw Error(message);
}

const original = Object.getOwnPropertyDescriptor(Error, 'prepareStackTrace');
const limit = Error.stackTraceLimit;
function collect() {
  const target = {};
  Error.captureStackTrace(target);
  return target;
}
function caller() { return collect(); }

try {
  check(limit === 10, 'default stackTraceLimit');
  Error.stackTraceLimit = 2;
  const target = caller();
  Error.stackTraceLimit = 1;
  let calls = 0;
  Error.prepareStackTrace = function (error, sites) {
    ++calls;
    check(this === Error && error === target, 'formatter arguments');
    check(typeof error.stack === 'string', 'recursive formatting');
    return sites;
  };
  const sites = target.stack;
  check(sites === target.stack && calls === 1, 'cache first formatting');
  check(sites.length === 2 && sites[0].getFunctionName() === 'collect' &&
        sites[1].getFunctionName() === 'caller', 'capture-time limit and frame order');
  for (const site of sites) {
    check(site.getFileName().endsWith('/stack.mjs') && site.getLineNumber() > 0 &&
          site.getColumnNumber() > 0 && !site.isNative() && !site.isEval(), 'source position');
    check(site.getThis() === undefined && site.getEvalOrigin() === undefined, 'no receiver or eval origin');
    check(String(site).includes('stack.mjs:' + site.getLineNumber() + ':' + site.getColumnNumber()),
          'formatted position');
  }
  const replacement = collect();
  replacement.stack = 42;
  check(replacement.stack === 42 && calls === 1, 'replace before formatting');

  const failed = collect();
  Error.prepareStackTrace = () => { throw target; };
  let caught;
  try { void failed.stack; } catch (error) { caught = error; }
  check(caught === target, 'propagate formatter failure');
  Error.prepareStackTrace = (_, frames) => frames;
  check(failed.stack.length === 1, 'retry after formatter failure');
  for (const n of [0, -1, NaN, 1.9]) {
    Error.stackTraceLimit = n;
    check(collect().stack.length === (n > 0 ? 1 : 0), 'numeric limit');
  }
  Error.stackTraceLimit = undefined;
  check(collect().stack === undefined, 'non-numeric limit');
  Error.stackTraceLimit = Infinity;
  const mapped = [0].map(collect)[0].stack;
  check(mapped[1].getFunctionName() === 'map' && mapped[1].getFileName() === null &&
        mapped[1].getLineNumber() === null && mapped[1].getColumnNumber() === null,
        'no invented source location for builtin');
  check(eval('collect()').stack[1].isEval(), 'eval frame');
  const skip = function duplicate() {
    const obj = {};
    Error.captureStackTrace(obj, skip);
    return obj.stack;
  };
  const outer = function duplicate() { return skip(); };
  check(outer().filter(site => site.getFunctionName() === 'duplicate').length === 1,
        'cutoff by identity');
  const empty = {};
  Error.captureStackTrace(empty, function absent() {});
  check(empty.stack.length === 0, 'no frames for absent cutoff');
} finally {
  Error.stackTraceLimit = limit;
  if (original) Object.defineProperty(Error, 'prepareStackTrace', original);
  else delete Error.prepareStackTrace;
}
console.log('stack ok');
