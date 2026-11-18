import fs from 'node:fs';import {arm} from 'host:faults';
fs.writeFileSync('view.tmp','seed');const n=fs.openSync('view.tmp',0x20000002);arm(7);try{fs.readSync(n,new Uint8Array(4),0,4,null);throw new Error('native view uncertainty absent');}catch(e){if(e.code!=='EACCES')throw e;}
