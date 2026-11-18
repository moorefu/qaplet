import process from 'node:process';
import EventEmitter from 'node:events';
import {observe} from 'host:process07';
if(process.listenerCount('warning')!==1) throw new Error('default printer inventory');
const emitter=new EventEmitter(),listener=()=>{};
try {emitter.on('one',listener);throw new Error('one-listener total exceeded');}
catch(error) {if(!(error instanceof RangeError) || error.code!=='ERR_QAPLET_LIMIT') throw error;}
if(emitter.listenerCount('one')!==0) throw new Error('rejected listener accepted');
process.removeAllListeners('warning');emitter.on('one',listener);emitter.removeAllListeners();observe();
