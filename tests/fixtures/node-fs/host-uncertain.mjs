import fs from 'node:fs';
import {arm} from 'host:faults';
const fd=fs.openSync('qaplet-fs-26-uncertain.tmp','w+');arm(2);
try{fs.closeSync(fd);throw new Error('close failure absent');}catch(e){if(e.code!=='EIO'||e.syscall!=='close')throw e;}
try{fs.writeSync(fd,'x');throw new Error('uncertain token usable');}catch(e){if(e.code!=='EBADF')throw e;}
