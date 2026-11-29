import fs from 'node:fs';import {arm,MAPPED_FLUSH_FAILURE} from 'host:faults';import {nativeError,eacces} from 'host:files';
fs.writeFileSync('flush.tmp','seed');const n=fs.openSync('flush.tmp',0x20000002);arm(MAPPED_FLUSH_FAILURE);try{fs.writeSync(n,'X',0);throw new Error('flush fault absent');}catch(e){if(e.code!=='EPERM'||e.errno!==-4048)throw e;}fs.closeSync(n);if(fs.readFileSync('flush.tmp','utf8')!=='Xeed')throw new Error('flush fault rolled back actual write');
const history=JSON.parse(nativeError()).synchronous_files;
const error=history.last_native_error;if(error.domain!=='errno'||error.value!==eacces)throw new Error('Node-visible EPERM changed native errno history');
const raw=history.last_raw_native_error;if(raw.domain!=='win32'||raw.value!==5)throw new Error('actual FlushViewOfFile error lost');
