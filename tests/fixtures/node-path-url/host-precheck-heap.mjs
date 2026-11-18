import path from 'node:path';import {observe} from 'host:path08';
const large='é'.repeat(4*1024*1024);let caught=false;
try{path.posix.normalize(large);}catch(e){if(!(e instanceof RangeError)||e.code!=='ERR_QAPLET_LIMIT')throw e;caught=true;}
if(!caught||path.posix.normalize('/a/../b')!=='/b')throw new Error('Large path preflight remains recoverable in a finite heap');observe();
