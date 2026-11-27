import { createRequire } from 'node:module';

async function expectMissingAttribute() {
  try {
    await import('#sample');
  } catch (error) {
    if (error.code === 'ERR_IMPORT_ATTRIBUTE_MISSING') return;
    throw error;
  }
  throw new Error('package JSON imported without its required attribute');
}

await expectMissingAttribute();
const options = { with: { type: 'json' } };
const imported = await import('#sample', options);
if (imported.default.value !== 15) throw new Error('package JSON decoded incorrectly');
await expectMissingAttribute();
if ((await import('./sample.json', options)).default !== imported.default) {
  throw new Error('package and relative JSON have different default identities');
}
if (createRequire(import.meta.url)('#sample') !== imported.default) {
  throw new Error('package JSON did not share its canonical CommonJS cache value');
}
