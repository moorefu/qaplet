const first = require('./data.json');
const path = Object.keys(require.cache).find(key => require.cache[key].exports === first);

async function verify() {
  const load = () => import('./data.json', {with: {type: 'json'}});
  const namespace = await load();
  if (namespace.default !== first || !require.cache[path].loaded) throw new Error('CJS JSON was not shared');
  first.value = 'mutated';
  if (namespace.default.value !== 'mutated') throw new Error('JSON mutation was not shared');

  const replacement = {value: 'replacement'};
  require.cache[path] = {exports: replacement, loaded: true};
  if (require('./data.json') !== replacement || (await load()).default !== first) throw new Error('Incorrect cache replacement');
  delete require.cache[path];
  if ((await load()).default !== first || Object.hasOwn(require.cache, path)) throw new Error('Existing JSON job repopulated CJS cache');
  const reloaded = require('./data.json');
  if (reloaded === first || reloaded.value !== 42) throw new Error('CJS JSON did not reload');
}

verify();
