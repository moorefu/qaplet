const check = (v,m) => { if (!v) throw Error(m); };
const first = require('./cjs-cache-child.cjs');
const name = first.filename;
check(first.runs === 1 && require.cache[name].loaded, 'successful cache');
require.cache[name] = {exports:42, loaded:true};
check(require('./cjs-cache-child.cjs') === 42, 'cache replacement');
delete require.cache[name];
const second = require('./cjs-cache-child.cjs');
check(second.runs === 2 && first !== second, 'delete and reexecute');
check(module.children.some(m => m.exports === first) && module.children.some(m => m.exports === second), 'old children remain held');
require.cache[name] = {exports:'injected', loaded:true};
check(require('./cjs-cache-child.cjs') === 'injected', 'ordinary injection');
const original = require('node:module');
require.cache.module = {exports:{shadow:true}, loaded:true};
require.cache['node:module'] = {exports:'ignored', loaded:true};
check(require('module').shadow && require('node:module') === original, 'bare override and node bypass');
require.cache.fs = {exports:'shadow unsupported builtin', loaded:true};
check(require('fs') === 'shadow unsupported builtin', 'known bare shadow');
let missing;
const injectedMissing=__filename.replace(/[^\\/]+$/, 'cjs-missing.cjs');
require.cache[injectedMissing]={exports:'must not resolve',loaded:true};
try { require('./cjs-missing.cjs'); } catch(e) { missing=e; }
check(missing.code === 'MODULE_NOT_FOUND' && missing instanceof Error && missing.requireStack[0] === __filename, 'missing fields');
delete require.cache[injectedMissing];
for (const value of [undefined, 1, {}, null]) { let e;try {require(value);}catch(x){e=x;}check(e instanceof TypeError && e.code==='ERR_INVALID_ARG_TYPE','request type'); }
let empty;try{require('');}catch(e){empty=e;}check(empty instanceof TypeError && empty.code==='ERR_INVALID_ARG_VALUE','empty request');
let extension;try{require('./cjs-cache-child');}catch(e){extension=e;}check(extension.code==='MODULE_NOT_FOUND','no cjs extension inference');
