import fs from 'node:fs';import {arm,REOPEN_UNSUPPORTED} from 'host:faults';
fs.writeFileSync('reopen-unsupported.tmp','seed');arm(REOPEN_UNSUPPORTED);
try{fs.openSync('reopen-unsupported.tmp',0x20000042);throw new Error('unsupported reopen fault absent');}catch(e){if(e.code!=='ENOSYS')throw e;}
if(fs.readFileSync('reopen-unsupported.tmp','utf8')!=='seed')throw new Error('unsupported reopen deleted payload');
fs.writeFileSync('reopen-runtime-usable.tmp','usable');
