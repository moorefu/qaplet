import fs from 'node:fs';
import path from 'node:path';
import {URL, pathToFileURL} from 'node:url';
function check(x){if(!x)throw new Error('private consumer mutated');}
const p=pathToFileURL(path.resolve('qaplet-fs-26-intrinsics.tmp'));
path.resolve=()=>{throw new Error('public resolver invoked');};
Object.defineProperty(URL.prototype,'hostname',{get(){throw new Error('public URL invoked');}});
Object.defineProperty(URL.prototype,'pathname',{get(){throw new Error('public URL invoked');}});
Buffer.from=()=>{throw new Error('public Buffer invoked');};
fs.writeFileSync(p,'hello');check(fs.readFileSync(p,'utf8')==='hello');
try{fs.openSync(Buffer.alloc(1));throw new Error('raw-byte path accepted');}catch(e){check(e.code==='ERR_QAPLET_UNSUPPORTED');}
const first=fs.openSync(p,'r');fs.closeSync(first);const second=fs.openSync(p,'r');check(first!==second);
try{fs.readSync(first,Buffer.alloc(1),0,1,null);throw new Error('stale accepted');}catch(e){check(e.code==='EBADF');}
fs.closeSync(second);
