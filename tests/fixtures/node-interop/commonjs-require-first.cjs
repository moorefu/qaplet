const filename = require.resolve('./commonjs-strings.cjs');
const old = require(filename);
old.naïve = 9;

(async () => {
  const namespace = await import('./commonjs-strings.cjs');
  if (namespace.default !== old || namespace['module.exports'] !== old || namespace.naïve !== 9)
    throw new Error('Require-first CommonJS export snapshot');

  const alias = await import('./%63ommonjs-strings.cjs');
  if (alias !== namespace || require('./commonjs-strings.cjs') !== old ||
      globalThis.stringModuleEvaluations !== 1)
    throw new Error('Equivalent URLs and require must share one CommonJS evaluation');

  old.naïve = 11;
  delete require.cache[filename];
  const fresh = require(filename);
  if ((await import('./commonjs-strings.cjs')) !== namespace ||
      globalThis.stringModuleEvaluations !== 2)
    throw new Error('Cache deletion must only re-evaluate the required CommonJS file');
  if (fresh === old || fresh.naïve !== 1 || namespace.default !== old ||
      namespace.default.naïve !== 11 || namespace.naïve !== 9)
    throw new Error('CommonJS reload changes the execution cache alone');
})();
