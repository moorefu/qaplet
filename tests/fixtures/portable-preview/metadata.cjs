// SPDX-License-Identifier: MIT
const key=require.resolve('./child.mjs')
const a=require('./child.mjs'), e=require.cache[key];
console.log('metadata', e.parent===module, e.path===__dirname, e.paths?.[0],e.paths?.length, typeof e.require, e.children.length)
if(e.require) console.log('recursive', e.require('./child.mjs')===a, e.children.length, e.children[0]===e);
console.log("parentChildren",module.children.length);
delete require.cache[key];
const next=require(key), f=require.cache[key];
console.log("reload",a===next,f===e,module.children.length,f.parent===module,f.path===__dirname);
import('./child.mjs').then(ns=>console.log('esm',a.default===ns.default,globalThis.eruns));
