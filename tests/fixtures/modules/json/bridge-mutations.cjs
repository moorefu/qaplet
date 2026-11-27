const fs = require('node:fs');
const json = {with: {type: 'json'}};

async function verify() {
  for (const scenario of ['exports', 'replacement', 'unfinished', 'deleted']) {
    const name = `./before-${scenario}.json`;
    fs.writeFileSync(name, '{"value":"original"}');
    const original = require(name);
    const path = Object.keys(require.cache).find(key => require.cache[key].exports === original);
    fs.writeFileSync(name, '{"value":"disk"}');

    const injected = {value: 'injected'};
    if (scenario === 'exports') require.cache[path].exports = injected;
    if (scenario === 'replacement') require.cache[path] = {exports: injected, loaded: true};
    if (scenario === 'unfinished') require.cache[path] = {exports: injected, loaded: false};
    if (scenario === 'deleted') delete require.cache[path];

    const value = (await import(name, json)).default;
    const fromCache = scenario === 'exports' || scenario === 'replacement';
    if (fromCache ? value !== injected : value.value !== 'disk') throw new Error(`Wrong bridge result for ${scenario}`);
    if (value === original || value !== require(name) || !require.cache[path].loaded) throw new Error(`Wrong bridge cache for ${scenario}`);
  }
}

verify();
