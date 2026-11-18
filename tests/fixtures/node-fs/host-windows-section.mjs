import fs from 'node:fs';import {arm,UNCERTAIN_HANDLE_CLOSE} from 'host:faults';
fs.writeFileSync('section.tmp','seed');const n=fs.openSync('section.tmp',0x20000002);arm(UNCERTAIN_HANDLE_CLOSE);try{fs.closeSync(n);throw new Error('native section uncertainty absent');}catch(e){if(e.code!=='EPERM'||e.errno!==-4048)throw e;}
