import fs from 'node:fs';
import {arm} from 'host:faults';
const p='qaplet-fs-26-partial.tmp';fs.writeFileSync(p,'______');const fd=fs.openSync(p,'r+');
arm(1);try{fs.writeFileSync(fd,'abcdef');throw new Error('write failure absent');}catch(e){if(e.code!=='ENOSPC'||e.syscall!=='write')throw e;}
const b=Buffer.alloc(6);arm(3);if(fs.readSync(fd,b,0,6,0)!==2)throw new Error('short read discarded');
if(fs.readFileSync(p,'utf8')!=='ab____')throw new Error('partial write rolled back');fs.closeSync(fd);
