const require = 42;
const module = await import('./support-identity.mjs?lexical#entry');
if (require !== 42 || module.ordinal !== 1) throw new Error('lexical ESM selection');
if (import.meta.main !== true || typeof import.meta.filename !== 'string' || typeof import.meta.dirname !== 'string') throw new Error('entry metadata');
