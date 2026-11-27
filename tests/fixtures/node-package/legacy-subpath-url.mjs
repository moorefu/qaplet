const name = 'legacy-url/a%20b.mjs';
const url = './node_modules/legacy-url/a%20b.mjs';
const decoded = await import(name);
const first = await import(`${name}?rev=1#part`);
const repeated = await import(`${name}?rev=1#part`);
const aliased = await import(`${url}?rev=1#part`);
const queryChanged = await import(`${name}?rev=2#part`);
const fragmentChanged = await import(`${name}?rev=1#other`);

if (decoded !== await import(url) || decoded.url !== new URL(url, import.meta.url).href) {
  throw Error('legacy package subpath percent decoding');
}
if (first !== repeated || first !== aliased || first.url !== new URL(`${url}?rev=1#part`, import.meta.url).href) {
  throw Error('legacy package subpath exact URL identity');
}
if (new Set([decoded, first, queryChanged, fragmentChanged]).size !== 4 ||
    !queryChanged.url.endsWith('?rev=2#part') || !fragmentChanged.url.endsWith('?rev=1#other')) {
  throw Error('legacy package subpath query and fragment identity');
}
