import fs from 'node:fs';
import {capture} from 'host:files';
const p='windows-quota.tmp';fs.writeFileSync(p,'safe');
try{fs.openSync(p,0x20000301);throw new Error('mapped section handle quota absent');}catch(e){if(!(e instanceof RangeError)||e.code!=='ERR_QAPLET_LIMIT')throw e;}
if(fs.readFileSync(p,'utf8')!=='safe')throw new Error('mapped quota truncated');capture(1);
