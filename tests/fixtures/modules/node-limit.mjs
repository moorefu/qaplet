const component = 'x'.repeat(32769);
const parent = import.meta.url;
const input = parent.slice(0, -'node-limit.mjs'.length) + component;
try {
  await import('./' + component);
  throw new Error('path limit accepted');
} catch (error) {
  if (!(error instanceof RangeError) || error.code !== 'ERR_QAPLET_LIMIT' ||
      !Object.hasOwn(error, 'input') || error.input !== input ||
      !Object.hasOwn(error, 'module') || error.module !== parent) throw error;
}
try {
  await import('node:qaplet-unprovided');
  throw new Error('unsupported module accepted');
} catch (error) {
  if (error.code !== 'ERR_QAPLET_UNSUPPORTED') throw error;
}
