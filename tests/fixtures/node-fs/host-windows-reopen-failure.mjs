import fs from 'node:fs';import {arm,REOPEN_FAILURE} from 'host:faults';
fs.writeFileSync('reopen-failure.tmp','seed');arm(REOPEN_FAILURE);
try{fs.openSync('reopen-failure.tmp',0x20000042);throw new Error('reopen fault absent');}catch(e){if(e.code!=='EACCES')throw e;}
if(fs.readFileSync('reopen-failure.tmp','utf8')!=='seed')throw new Error('failed reopen deleted payload');
fs.writeFileSync('reopen-runtime-usable.tmp','usable');
