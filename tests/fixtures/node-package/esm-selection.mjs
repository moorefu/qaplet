import fs from 'node:fs';
const first = await import('one');
fs.writeFileSync(new URL('./node_modules/one/a', import.meta.url), 'export const value=99;');
const again = await import('one');
if (first !== again || again.value !== 42) throw Error('ESM selected identity changed');
