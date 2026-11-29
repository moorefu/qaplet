import fs from 'node:fs';import {arm,SECTION_CREATION_FAILURE} from 'host:faults';import {nativeError} from 'host:files';
fs.writeFileSync('map-failure.tmp','seed');arm(SECTION_CREATION_FAILURE);try{fs.openSync('map-failure.tmp',0x20000002);throw new Error('map failure absent');}catch(e){if(e.code!=='ENOMEM')throw e;}
if(fs.readFileSync('map-failure.tmp','utf8')!=='seed')throw new Error('failed map corrupted file');
const history=JSON.parse(nativeError()).synchronous_files;
const observed=history.last_native_error;if(observed.domain!=='errno'||observed.value<=0)throw new Error('native mapped error origin lost');
const raw=history.last_raw_native_error;if(raw.domain!=='win32'||raw.value!==8)throw new Error('actual section-creation error lost');
