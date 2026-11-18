import os from 'node:os';import {observe,nativeStatus} from 'host:process07';
let caught=0;for(let i=0;i<2;++i){try{os.release();}catch(error){++caught;
  if(!(error instanceof Error) || error.name!=='SystemError' || error.code!=='ERR_SYSTEM_ERROR' || error.info?.nativeErrorDomain!=='ntstatus' || error.info?.nativeError!==nativeStatus || error.info?.syscall!=='RtlGetVersion' || error.errno!==undefined)throw new Error('actual native status domain');
}}
if(caught!==2)throw new Error('ordinary native query reuse');
const query=JSON.parse(observe()).process_view.last_os_release_query;
if(!query.observed || query.domain!=='ntstatus' || query.status!==nativeStatus || !query.failed)throw new Error('native operation status record');
