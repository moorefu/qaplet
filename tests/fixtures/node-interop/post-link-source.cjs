const { writeFileSync } = require('node:fs');
const path = require.resolve('./post-link-target.cjs');

(async function checkLinkFailure() {
  let caught;
  try { await import('./post-link-missing.mjs'); } catch (error) { caught = error; }
  if (!(caught instanceof SyntaxError) || globalThis.postLinkRuns !== undefined)
    throw new Error('the missing export must fail during link before either module runs');

  writeFileSync(path, 'exports.present = 2;\n');
  const retained = require(path);
  if (retained.present !== 1 || globalThis.postLinkRuns !== 1)
    throw new Error('the successful preparse must retain the original CommonJS source');
  const namespace = await import('./post-link-target.cjs');
  if (namespace.default !== retained || namespace.present !== 1 || globalThis.postLinkRuns !== 1)
    throw new Error('subsequent CommonJS import must share the execution of the retained source');
})();
