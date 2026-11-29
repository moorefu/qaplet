import fs from 'node:fs';

await fs.promises.rm('tree', { recursive: true });
if (fs.existsSync('tree')) throw new Error('the owned tree still exists');
if (fs.readFileSync('target/keep', 'utf8') !== 'keep') throw new Error('removal followed a link outside the tree');
