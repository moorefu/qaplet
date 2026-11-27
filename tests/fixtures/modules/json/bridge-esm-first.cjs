const jsonImport = {with: {type: 'json'}};
const load = suffix => import('./data.json' + suffix, jsonImport);
const cached = () => Object.entries(require.cache).find(([path]) => path.endsWith('data.json'))?.[1];

async function verify() {
  const query = await load('?independent');
  const hash = await load('#independent');
  if (cached()) throw new Error('Suffixed JSON populated CJS cache');
  if (query.default === hash.default) throw new Error('Query and hash shared an object');

  const plain = await load('');
  if (plain.default === query.default || plain.default === hash.default) throw new Error('Unsuffixed JSON shared a suffixed object');
  if (cached()?.exports !== plain.default || !cached().loaded) throw new Error('Unsuffixed JSON did not populate CJS cache');
  if (require('./data.json') !== plain.default) throw new Error('CJS did not read the bridged JSON');
}

verify();
