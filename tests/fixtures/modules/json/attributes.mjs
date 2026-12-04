async function mustReject(promise, code) {
  try {
    await promise;
  } catch (error) {
    if (error instanceof TypeError && error.code === code) return;
    throw error;
  }
  throw new Error('Import unexpectedly succeeded');
}

const jsonImport = {with: {type: 'json'}};
await mustReject(import('./data.json'), 'ERR_IMPORT_ATTRIBUTE_MISSING');
await mustReject(import('./data.json', {with: {type: 'javascript'}}), 'ERR_IMPORT_ATTRIBUTE_UNSUPPORTED');
await mustReject(import('./data.json', {with: {type: 'json', extra: 'x'}}), 'ERR_IMPORT_ATTRIBUTE_UNSUPPORTED');
await mustReject(import('./data.json', {with: {type: 1}}), undefined);
await mustReject(import('./data.json', {with: null}), undefined);
const result = await import('./data.json', jsonImport);
if (Object.keys(result).join(',') !== 'default' || result.default.value !== 42) throw new Error('Wrong JSON namespace');
await mustReject(import('./data.json'), 'ERR_IMPORT_ATTRIBUTE_MISSING');
await mustReject(import('./data.json', {with: {type: 'javascript'}}), 'ERR_IMPORT_ATTRIBUTE_UNSUPPORTED');
await mustReject(import('node:process', jsonImport), 'ERR_IMPORT_ATTRIBUTE_TYPE_INCOMPATIBLE');
if (await import('./data.json', jsonImport) !== result) throw new Error('JSON job changed');
