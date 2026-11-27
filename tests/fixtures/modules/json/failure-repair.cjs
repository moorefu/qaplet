const fs = require('node:fs');
const json = {with: {type: 'json'}};
const put = (name, text) => fs.writeFileSync(name, text);
const load = name => import('./' + name, json);

function checkError(error, ErrorType, code) {
  if (!(error instanceof ErrorType) || error.code !== code) {
    throw new Error(`Expected ${ErrorType.name}/${code}`, {cause: error});
  }
  return error;
}

function syncError(action, ErrorType, code) {
  try { action(); } catch (error) { return checkError(error, ErrorType, code); }
  throw new Error('Require unexpectedly succeeded');
}

async function rejected(promise, ErrorType, code) {
  try { await promise; } catch (error) { return checkError(error, ErrorType, code); }
  throw new Error('Import unexpectedly succeeded');
}

async function verify() {
  syncError(() => require('./cjs-missing.json'), Error, 'MODULE_NOT_FOUND');
  put('cjs-missing.json', '{');
  syncError(() => require('./cjs-missing.json'), SyntaxError, undefined);
  if (Object.keys(require.cache).some(key => key.endsWith('cjs-missing.json'))) throw new Error('Failed CJS cache entry retained');
  put('cjs-missing.json', '17');
  if (require('./cjs-missing.json') !== 17) throw new Error('Require failed to retry a repaired file');

  await rejected(load('esm-missing.json'), Error, 'ERR_MODULE_NOT_FOUND');
  put('esm-missing.json', '{');
  const parseError = await rejected(load('esm-missing.json'), SyntaxError, undefined);
  if (await rejected(load('esm-missing.json'), SyntaxError, undefined) === parseError) throw new Error('Parse error was frozen');
  put('esm-missing.json', '23');
  if ((await load('esm-missing.json')).default !== 23) throw new Error('Import failed to retry a repaired file');

  put('nested.json', '{');
  put('parent.mjs', "import value from './nested.json' with {type:'json'}; export default value;");
  await rejected(import('./parent.mjs'), SyntaxError, undefined);
  put('nested.json', '42');
  if ((await import('./parent.mjs')).default !== 42) throw new Error('Parent did not retry its failed JSON dependency');

  put('static-missing.mjs', "import data from './nested.json'; export default data;");
  await rejected(import('./static-missing.mjs'), TypeError, 'ERR_IMPORT_ATTRIBUTE_MISSING');
  put('static-wrong.mjs', "import data from './nested.json' with {type:'text'}; export default data;");
  await rejected(import('./static-wrong.mjs'), TypeError, 'ERR_IMPORT_ATTRIBUTE_UNSUPPORTED');

  put('link.mjs', "import {absent} from './nested.json' with {type:'json'}; export default absent;");
  const linkError = await rejected(import('./link.mjs'), SyntaxError, undefined);
  put('link.mjs', 'export default 31;');
  if (await rejected(import('./link.mjs'), SyntaxError, undefined) !== linkError) throw new Error('Link error lost its identity');
  if ((await import('./link.mjs?fresh')).default !== 31) throw new Error('New URL did not retry link failure');

  put('eval.mjs', 'globalThis.hits = (globalThis.hits || 0) + 1; throw new Error("evaluation");');
  const evalError = await rejected(import('./eval.mjs'), Error, undefined);
  put('eval.mjs', 'export default 37;');
  if (await rejected(import('./eval.mjs'), Error, undefined) !== evalError || globalThis.hits !== 1) throw new Error('Evaluation error was retried');
  if ((await import('./eval.mjs?fresh')).default !== 37) throw new Error('New URL did not recover evaluation');
}

verify();
