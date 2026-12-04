const filename = require.resolve('./commonjs-strings.cjs');
const old = require(filename);
old.naïve = 9;

(async () => {
  const namespace = await import('./commonjs-strings.cjs');
  if (namespace.default !== old || namespace['module.exports'] !== old || namespace.naïve !== 9)
    throw new Error('Require-first CommonJS export snapshot');

  old.naïve = 11;
  delete require.cache[filename];
  const fresh = require(filename);
  if (fresh === old || fresh.naïve !== 1 || namespace.default !== old ||
      namespace.default.naïve !== 11 || namespace.naïve !== 9)
    throw new Error('CommonJS reload changes the execution cache alone');
})();
