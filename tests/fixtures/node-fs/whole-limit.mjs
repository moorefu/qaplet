import fs from 'node:fs';
const p='qaplet-fs-26-whole.tmp';fs.writeFileSync(p,'A'.repeat(8388608));
const b=fs.readFileSync(p);if(!Buffer.isBuffer(b)||b.length!==8388608||b[8388607]!==65)throw new Error('whole-file output/limit');
