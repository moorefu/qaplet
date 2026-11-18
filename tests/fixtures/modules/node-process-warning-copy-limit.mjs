import process from 'node:process';import EventEmitter from 'node:events';
import {onEvent} from 'qaplet:events';import {observe} from 'host:process07';
const emitter=new EventEmitter();emitter.setMaxListeners(1);let delivered=0;
const warning=new Promise(resolve=>process.once('warning',value=>{if(value.emitter!==emitter)throw new Error('older warning changed');++delivered;resolve();}));
emitter.on('event',()=>{});emitter.on('event',()=>{});
let caught=false;try{process.emit('warning',new Error('manual queued copy'));}
catch(error){caught=true;if(!(error instanceof RangeError) || error.code!=='ERR_QAPLET_LIMIT')throw error;}
if(!caught || delivered!==0)throw new Error('copy limit refused before older delivery');
await warning;if(delivered!==1)throw new Error('older warning lost or duplicated');
await new Promise(resolve=>onEvent(()=>{process.emit('warning',new Error('qaplet07 printer reuse'));observe();resolve();}));
