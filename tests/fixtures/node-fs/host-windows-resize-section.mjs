import fs from 'node:fs';import {arm,UNCERTAIN_HANDLE_CLOSE} from 'host:faults';
fs.writeFileSync('resize-section.tmp','seed');const n=fs.openSync('resize-section.tmp',0x20000002);arm(UNCERTAIN_HANDLE_CLOSE);try{fs.writeSync(n,'X',100);throw new Error('resize section uncertainty absent');}catch(e){if(e.code!=='EPERM'||e.errno!==-4048)throw e;}
