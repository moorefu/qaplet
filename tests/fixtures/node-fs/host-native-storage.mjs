import fs from 'node:fs';
import {capture} from 'host:files';
try{fs.openSync('x'.repeat(8000),'w');throw new Error('native storage precheck absent');}catch(e){if(!(e instanceof RangeError)||e.code!=='ERR_QAPLET_LIMIT')throw e;}
fs.writeFileSync('qaplet-fs-26-native-storage.tmp','ok');if(fs.readFileSync('qaplet-fs-26-native-storage.tmp','utf8')!=='ok')throw new Error('native storage precheck poisoned runtime');capture(1);
