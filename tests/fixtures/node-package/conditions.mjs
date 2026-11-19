import fs from 'node:fs';if(typeof fs.fstatSync==='function')for(const fd of [0,1,2])if(!fs.fstatSync(fd).isFile())throw Error('regular stdio');
import {check} from './assert.mjs';
for(const [name,value] of [['require','import'],['node','node'],['module-sync','module-sync'],['default','default'],['node-addons','node'],['array-invalid','a'],['array-null','a'],['array-unmatched','a'],['nested','a'],['numeric-string','a']])check((await import('esm-'+name)).value===value,'condition '+name);
check((await import('esm-patterns')).value==='a','root');check((await import('esm-patterns/x')).value==='b','exact');check((await import('esm-patterns/features/item')).value==='a','specific pattern');check((await import('esm-patterns/item')).value==='b','general pattern');check((await import('esm-query')).value==='a','target URL query');
check((await import('#local')).value==='self'&&(await import('#external')).value==='node'&&(await import('#pattern/item')).value==='pattern','imports');check((await import('fixture-self/self')).value==='self','self reference');
if((await import('@scope/selected')).value!==51)throw Error('scoped package');
if((await import('#array')).value!=='self'||await import('#builtin')!==await import('node:path'))throw Error('external imports selection');
