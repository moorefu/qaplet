import fs from 'node:fs';import {arm} from 'host:faults';
fs.writeFileSync('section.tmp','seed');const n=fs.openSync('section.tmp',0x20000002);arm(6);try{fs.closeSync(n);throw new Error('native section uncertainty absent');}catch(e){if(e.code!=='EACCES')throw e;}
