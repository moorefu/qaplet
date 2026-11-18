import fs from 'node:fs';import {arm} from 'host:faults';
fs.writeFileSync('flush.tmp','seed');const n=fs.openSync('flush.tmp',0x20000002);arm(16);try{fs.writeSync(n,'X',0);throw new Error('flush fault absent');}catch(e){if(e.code!=='EACCES')throw e;}fs.closeSync(n);if(fs.readFileSync('flush.tmp','utf8')!=='Xeed')throw new Error('flush fault rolled back actual write');
