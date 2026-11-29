import { existsSync, mkdirSync, rmSync, writeFileSync } from 'node:fs';

mkdirSync('rm-tree/a/b', { recursive: true });
mkdirSync('rm-tree/c', { recursive: true });
writeFileSync('rm-tree/a/b/first', '1');
writeFileSync('rm-tree/c/second', '2');
writeFileSync('outside', 'preserved');
if (rmSync('rm-tree', { recursive: true }) !== undefined) throw new Error('rm return value');
if (existsSync('rm-tree')) throw new Error('rm left the tree');
if (!existsSync('outside')) throw new Error('rm touched an unrelated path');
if (rmSync('rm-tree', { recursive: true, force: true }) !== undefined) throw new Error('forced missing tree');
