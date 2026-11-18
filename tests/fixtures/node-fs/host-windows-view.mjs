import fs from 'node:fs';
import {capture} from 'host:files';
const p='windows-view-quota.tmp',n=fs.openSync(p,0x20000302);
try{fs.writeSync(n,'X',65535);throw new Error('mapped view quota absent');}catch(e){if(!(e instanceof RangeError)||e.code!=='ERR_QAPLET_LIMIT')throw e;}
fs.closeSync(n);if(fs.readFileSync(p).length!==0)throw new Error('view refusal grew file');capture(1);
