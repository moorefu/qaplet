import {observe} from 'host:timers';
import {setTimeout as sleep} from 'node:timers/promises';
const controller=new AbortController(),reason={tag:'abort'};
const signal=controller.signal,add=signal.addEventListener,setupError={};
signal.addEventListener=function(...args){add.apply(this,args);throw setupError;};
signal.removeEventListener=function(){throw new Error('public removal override');};
let partial;
try{await sleep(60000,17,{signal});}catch(error){partial=error;}
if(partial!==setupError)throw new Error('partial listener changed setup error');
observe('rolled-back');
delete signal.addEventListener;delete signal.removeEventListener;
let count=0;
const pending=sleep(60000,17,{signal:controller.signal}).then(()=>{throw new Error('aborted timer resolved');},error=>{if(error.name!=='AbortError'||error.code!=='ABORT_ERR'||error.cause!==reason)throw new Error('abort identity');count++;});
observe('pending');
let refused,sync=false,error;
try{refused=sleep(60000,42,{signal:controller.signal});}catch(e){sync=true;}
if(sync || !(refused instanceof Promise))throw new Error('quota rejection channel');
try{await refused;}catch(e){error=e;}
if(!(error instanceof RangeError)||error.code!=='ERR_QAPLET_LIMIT')throw new Error('listener quota');
observe('refused');
controller.abort(reason);controller.abort({});await pending;
if(count!==1)throw new Error('settlement count');
observe('aborted');
const recovered=sleep(1,99,{signal:new AbortController().signal});
observe('recovered');
if(await recovered!==99)throw new Error('recovered timer value');
observe('settled');
