if (typeof require !== 'undefined' || typeof module !== 'undefined' || this !== undefined || !import.meta.main) throw new Error('module package type');
await Promise.resolve();
const nested = await import('./nested/child.js');
if (nested.value !== 42) throw new Error('nearest package scope');
