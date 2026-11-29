import fs from 'node:fs';import {arm,MAPPED_COPY_FAILURE} from 'host:faults';import {nativeError} from 'host:files';
fs.writeFileSync('copy-failure.tmp','seed');const n=fs.openSync('copy-failure.tmp',0x20000002);arm(MAPPED_COPY_FAILURE);try{fs.readSync(n,new Uint8Array(4),0,4,0);throw new Error('mapped copy fault absent');}catch(e){if(e.code!=='EFAULT')throw e;}fs.closeSync(n);
if(fs.readFileSync('copy-failure.tmp','utf8')!=='seed')throw new Error('mapped copy fault corrupted file');
const history=JSON.parse(nativeError()).synchronous_files;
const observed=history.last_native_error;if(observed.domain!=='errno'||observed.value<=0)throw new Error('native mapped error origin lost');
const raw=history.last_raw_native_error;if(raw.domain!=='ntstatus'||raw.value!==-1073741819)throw new Error('originating NtReadVirtualMemory status lost');
