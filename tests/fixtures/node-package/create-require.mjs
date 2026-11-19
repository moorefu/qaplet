import fs from 'node:fs';if(typeof fs.fstatSync==='function')for(const fd of [0,1,2])if(!fs.fstatSync(fd).isFile())throw Error('regular stdio');
import {createRequire} from 'node:module';import {URL,fileURLToPath} from 'node:url';import {check,rejected} from './assert.mjs';
const r=createRequire(import.meta.url);check(r('entry-pkg')===42,'URL string base');check(createRequire(new URL(import.meta.url))('entry-pkg')===42,'URL object base');check(createRequire(import.meta.filename)('entry-pkg')===42,'native absolute base');
for(const input of [undefined,null,1,{}, {href:import.meta.url},'relative.cjs','https://example.invalid/a'])await rejected(()=>createRequire(input),'ERR_INVALID_ARG_VALUE',TypeError);
check(r.resolve('entry-pkg').replaceAll('\\','/').endsWith('/entry-pkg/answer.cjs'),'resolve canonical file');check(r.resolve('node:fs',{paths:[]})==='node:fs','builtin empty paths');check(r.resolve.paths('node:fs')===null,'builtin paths');check(Array.isArray(r.resolve.paths('entry-pkg')),'lookup paths');
await rejected(()=>r.resolve('entry-pkg',{paths:[]}), 'MODULE_NOT_FOUND');for(const paths of [null,1,'x',{}])await rejected(()=>r.resolve('entry-pkg',{paths}),'ERR_INVALID_ARG_VALUE',TypeError);
const sub=new URL('./sub/',import.meta.url);check(createRequire(sub)('entry-pkg')===99,'trailing slash URL');check(createRequire(new URL('./sub',import.meta.url))('entry-pkg')===42,'filename URL without slash');check(r.resolve('entry-pkg',{paths:[fileURLToPath(sub)]}).replaceAll('\\','/').endsWith('/sub/node_modules/entry-pkg/index.js'),'paths search override');
check(r.name==='require'&&r.length===1&&r.resolve.name==='resolve'&&r.resolve.length===2&&r.resolve.paths.name==='paths'&&r.resolve.paths.length===1,'callable metadata');
let reads=0;const marker={get name(){throw Error('source error inspected')}};
for(const options of [{get paths(){++reads;throw marker}},{paths:new Proxy([],{get(target,key){if(key==='length'){++reads;throw marker}return target[key]}})},{paths:new Proxy(['ignored'],{get(target,key){if(key==='0'){++reads;throw marker}return target[key]}})}]){let caught;try{r.resolve('entry-pkg',options)}catch(e){caught=e}check(caught===marker,'option source error identity')}
check(reads===3,'option getters once');
check(r.cache[r.resolve('entry-pkg')].parent.filename===import.meta.filename,'synthetic parent filename');
let missing;try{r.resolve('missing-package')}catch(e){missing=e}check(missing.code==='MODULE_NOT_FOUND'&&missing.requireStack[0]===import.meta.filename,'synthetic require stack');
await rejected(()=>createRequire('file:///bad%2fpath'),'ERR_INVALID_ARG_VALUE',TypeError);
if(process.platform==='win32')await rejected(()=>createRequire('file:///bad%5cpath'),'ERR_INVALID_ARG_VALUE',TypeError);else check(typeof createRequire('file:///bad%5cpath')==='function','POSIX encoded backslash file URL');
let conversions=0;const custom=new URL(import.meta.url);custom.toString=()=>{++conversions;return import.meta.url};check(createRequire(custom)('entry-pkg')===42&&conversions===1,'URL conversion once');
const subRequire=createRequire(sub);let subMissing;try{subRequire.resolve('missing-package')}catch(e){subMissing=e}check(subMissing.requireStack[0].replaceAll('\\','/').endsWith('/sub/noop.js'),'directory proxy filename');
const processView=(await import('node:process')).default,oldCwd=processView.cwd();try{processView.chdir(fileURLToPath(sub));check(r.resolve('entry-pkg',{paths:['.']}).replaceAll('\\','/').endsWith('/sub/node_modules/entry-pkg/index.js'),'relative lookup paths use current instance cwd')}finally{processView.chdir(oldCwd)}
await rejected(()=>r.resolve('entry-pkg',{paths:[1]}),'ERR_INVALID_ARG_TYPE',TypeError);
if(process.platform==='win32')check(typeof createRequire('file://invalid-host/path')==='function','UNC URL base without IO');else await rejected(()=>createRequire('file://invalid-host/path'),'ERR_INVALID_ARG_VALUE',TypeError);
check(r.resolve.paths('entry-pkg')[0].replaceAll('\\','/')===import.meta.dirname.replaceAll('\\','/')+'/node_modules'&&r.resolve.paths('./local')[0]===import.meta.dirname,'declared lookup paths');
check(r.resolve('fixture-self/self',{paths:[]})===r.resolve('fixture-self/self'),'self before paths override');check(r.resolve('#local',{paths:[]})===r.resolve('#local'),'imports before paths override');check(r(r.resolve('entry-pkg'))===42,'absolute resolved filename require');if(process.platform==='win32')check(r('.\\search\\file')===43,'native relative separators');
await rejected(()=>r.resolve('entry-pkg',{paths:[fileURLToPath(sub),1]}),'ERR_INVALID_ARG_TYPE',TypeError);
