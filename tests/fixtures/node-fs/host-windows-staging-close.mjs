import fs from 'node:fs';import {arm,UNCERTAIN_STAGING_CLOSE} from 'host:faults';import {nativeError} from 'host:files';
fs.writeFileSync('staging-close.tmp','seed');arm(UNCERTAIN_STAGING_CLOSE);
try{fs.openSync('staging-close.tmp',0x20000042);throw new Error('staging close fault absent');}catch(e){if(e.code!=='EACCES')throw e;}
if(JSON.parse(nativeError()).synchronous_files.last_native_error.domain!=='errno')throw new Error('staging close lost native provenance');
fs.writeFileSync('staging-runtime-usable.tmp','usable');
