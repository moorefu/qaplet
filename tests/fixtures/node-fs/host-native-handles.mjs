import fs from 'node:fs';
import {capture} from 'host:files';
const p='qaplet-fs-26-native-handles.tmp';fs.writeFileSync(p,'safe');const n=fs.openSync(p,'r');
try{fs.openSync(p,'w');throw new Error('native handle quota absent');}catch(e){if(!(e instanceof RangeError)||e.code!=='ERR_QAPLET_LIMIT')throw e;}
try{fs.openSync(p,process.platform==='win32'?0x301:0x241);throw new Error('numeric native handle quota absent');}catch(e){if(!(e instanceof RangeError)||e.code!=='ERR_QAPLET_LIMIT')throw e;}
fs.closeSync(n);if(fs.readFileSync(p,'utf8')!=='safe')throw new Error('native quota truncated');capture(1);
