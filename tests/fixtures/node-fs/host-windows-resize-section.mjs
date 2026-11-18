import fs from 'node:fs';import {arm} from 'host:faults';
fs.writeFileSync('resize-section.tmp','seed');const n=fs.openSync('resize-section.tmp',0x20000002);arm(6);try{fs.writeSync(n,'X',100);throw new Error('resize section uncertainty absent');}catch(e){if(e.code!=='EACCES')throw e;}
