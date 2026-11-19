const fs=require('node:fs');if(typeof fs.fstatSync==='function')for(const fd of [0,1,2])if(!fs.fstatSync(fd).isFile())throw Error('regular stdio');
const check=require('./assert.cjs');
for(const [name,value] of [['require','require'],['node','node'],['module-sync','module-sync'],['default','default'],['node-addons','node'],['array-invalid','a'],['array-null','a'],['array-unmatched','a'],['nested','a'],['numeric-string','a']])check(require('cjs-'+name)===value,'condition '+name);
check(require('cjs-patterns')==='a','root');check(require('cjs-patterns/x')==='b','exact');check(require('cjs-patterns/features/item')==='a','specific pattern');check(require('cjs-patterns/item')==='b','general pattern');check(require('cjs-query')==='a','query strips for require');
check(require('#local')==='self'&&require('#external')==='node'&&require('#pattern/item')==='pattern','imports');check(require('fixture-self/self')==='self','self reference');
if(require('@scope/selected')!==51)throw Error('scoped package');
if(require('#array')!=='self'||require('#builtin')!==require('node:path'))throw Error('external imports selection');
