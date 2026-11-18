import fs from 'node:fs';
import {arm,UNCERTAIN_CLOSE} from 'host:faults';
const fd=fs.openSync('qaplet-fs-26-uncertain.tmp','w+');arm(UNCERTAIN_CLOSE);
try{fs.closeSync(fd);throw new Error('close failure absent');}catch(e){if(e.code!=='EIO'||e.syscall!=='close')throw e;}
try{fs.writeSync(fd,'x');throw new Error('uncertain token usable');}catch(e){if(e.code!=='EBADF')throw e;}
