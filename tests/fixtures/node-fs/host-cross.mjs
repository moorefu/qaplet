import fs from 'node:fs';
import {capture,token,nativeError,enoent} from 'host:files';
try{fs.writeSync(token,'x');throw new Error('foreign fd accepted');}catch(e){if(e.code!=='EBADF')throw e;}
const state=()=>JSON.parse(nativeError()).synchronous_files;
let detail=state().last_native_error;
if(detail.domain!=='none'||detail.value!==0)throw new Error('logical fd invented native errno');
if(state().last_raw_native_error.domain!=='none'||state().last_raw_native_error.value!==0)throw new Error('logical fd invented a raw error');
try{fs.openSync('not-present-directory/child','r');throw new Error('native missing path accepted');}catch(e){if(e.code!=='ENOENT')throw e;}
detail=state().last_native_error;
if(detail.domain!=='errno'||detail.value!==enoent)throw new Error('actual native error domain lost');
const raw=state().last_raw_native_error;
if(process.platform==='win32' ? raw.domain!=='win32'||raw.value!==2 : raw.domain!=='errno'||raw.value!==enoent)throw new Error('actual raw open error lost: '+JSON.stringify(raw));
try{fs.writeSync(token,'x');throw new Error('foreign fd accepted');}catch(e){if(e.code!=='EBADF')throw e;}
if(state().last_native_error.value!==enoent || state().last_raw_native_error.domain!==raw.domain || state().last_raw_native_error.value!==raw.value)throw new Error('logical error overwrote native history');
const own=fs.openSync('qaplet-fs-26-other.tmp','w+');capture(own);fs.closeSync(own);
