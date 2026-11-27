import { importHere } from 'target-url/check';

const direct = './node_modules/target-url/entry.mjs?token=%2F#%5c';
const exported = await import('target-url');
const imported = await importHere('#suffix');
const variant = await import('target-url/variant');

if (exported !== imported || exported !== await import(direct) ||
    exported.url !== new URL(direct, import.meta.url).href) {
  throw Error('package targets retain encoded query and fragment');
}
if (variant === exported || !variant.url.endsWith('?token=%2f#%5c')) {
  throw Error('package targets preserve the exact suffix');
}

for (const load of [() => import('target-url/bad'), () => importHere('#bad')]) {
  let caught;
  try { await load(); } catch (error) { caught = error; }
  if (!(caught instanceof TypeError) || caught.code !== 'ERR_INVALID_MODULE_SPECIFIER') {
    throw Error('package target encoded pathname separator');
  }
}
