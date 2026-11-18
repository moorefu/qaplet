import fs from 'node:fs';
import {capture,token,nativeError,enoent} from 'host:files';
try{fs.writeSync(token,'x');throw new Error('foreign fd accepted');}catch(e){if(e.code!=='EBADF')throw e;}
let detail=JSON.parse(nativeError()).synchronous_files.last_native_error;
if(detail.domain!=='none'||detail.value!==0)throw new Error('logical fd invented native errno');
try{fs.openSync('not-present-directory/child','r');throw new Error('native missing path accepted');}catch(e){if(e.code!=='ENOENT')throw e;}
detail=JSON.parse(nativeError()).synchronous_files.last_native_error;
if(detail.domain!=='errno'||detail.value!==enoent)throw new Error('actual native error domain lost');
try{fs.writeSync(token,'x');throw new Error('foreign fd accepted');}catch(e){if(e.code!=='EBADF')throw e;}
if(JSON.parse(nativeError()).synchronous_files.last_native_error.value!==enoent)throw new Error('logical error overwrote native history');
const own=fs.openSync('qaplet-fs-26-other.tmp','w+');capture(own);fs.closeSync(own);
