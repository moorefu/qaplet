import fs from 'node:fs';
import {capture,token} from 'host:files';
try{fs.writeSync(token,'x');throw new Error('foreign fd accepted');}catch(e){if(e.code!=='EBADF')throw e;}
const own=fs.openSync('qaplet-fs-26-other.tmp','w+');capture(own);fs.closeSync(own);
