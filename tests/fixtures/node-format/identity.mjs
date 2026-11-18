const first = await import('./support-identity.mjs?one#part');
const same = await import(new URL('./support-identity.mjs?one#part', import.meta.url).href);
const query = await import('./support-identity.mjs?two#part');
const fragment = await import('./support-identity.mjs?one#other');
const empty = await import('./support-identity.mjs?');
const absent = await import('./support-identity.mjs');
if (first !== same || first.ordinal !== 1 || query.ordinal !== 2 || fragment.ordinal !== 3 || empty.ordinal !== 4 || absent !== empty) throw new Error('complete URL identity');
if (!first.meta.url.endsWith('?one#part') || first.meta.filename !== query.meta.filename || first.meta.dirname !== fragment.meta.dirname) throw new Error('URL metadata');
if (import.meta.main !== true || !import.meta.filename.endsWith('identity.mjs')) throw new Error('main metadata');
