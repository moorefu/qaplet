import fs from 'node:fs';import {arm,OBSERVE_SEQUENTIAL,OBSERVE_RANDOM,OBSERVE_TEMPORARY,OBSERVE_MAPPED_WRITE_ACCESS,OBSERVE_EXISTING_READ} from 'host:faults';import {nativeError} from 'host:files';
fs.writeFileSync('hint.tmp','seed');
arm(OBSERVE_EXISTING_READ);
if(fs.readFileSync('hint.tmp','utf8')!=='seed')throw new Error('plain read changed contents');
for(const [probe,flags,path]of [[OBSERVE_SEQUENTIAL,0x1122,'new-short.tmp'],[OBSERVE_RANDOM,0x12,'hint.tmp'],[OBSERVE_MAPPED_WRITE_ACCESS,0x20000001,'hint.tmp'],[OBSERVE_TEMPORARY,0x142,'new-temporary.tmp']]){arm(probe);const n=fs.openSync(path,flags);fs.closeSync(n);}
fs.writeFileSync('access.tmp','seed');const n=fs.openSync('access.tmp',0x20000001);let rejected=false;try{fs.readSync(n,new Uint8Array(1),0,1,0);}catch(e){if(e.code!=='EBADF')throw e;rejected=true;}if(!rejected)throw new Error('mapped emulated access absent');fs.closeSync(n);if(JSON.parse(nativeError()).synchronous_files.last_native_error.domain!=='none')throw new Error('emulated access falsely reported OS error');
let deleted=false;try{fs.readFileSync('new-temporary.tmp');}catch(e){if(e.code!=='ENOENT')throw e;deleted=true;}if(!deleted)throw new Error('native temporary deletion absent');
