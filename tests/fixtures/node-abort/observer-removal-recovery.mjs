// Controlled GC reachability plus public copied-quota refusal and recovery.
const controlledNode=typeof gc==='function';
async function collect(){for(let index=0;index<12;index++){if(controlledNode){await new Promise(setImmediate);gc();}else await Promise.resolve();}}
let calls=0;
function setup(){
  const source=new AbortController(), other=new AbortController();
  const left=AbortSignal.any([source.signal,other.signal]);
  const right=AbortSignal.any([source.signal]);
  const result=AbortSignal.any([left,right]);
  const listener=()=>{calls++;};result.addEventListener('abort',listener);
  result.removeEventListener('abort',listener);
  result.addEventListener('abort',listener);
  return {source,other,reference:new WeakRef(result),listener};
}
const removed=setup(), completed=setup();
await collect();
if(!removed.reference.deref() || !completed.reference.deref())throw new Error('reobserved composite collected');
removed.reference.deref().removeEventListener('abort',removed.listener);
const reason={winner:true};completed.source.abort(reason);
if(calls!==1 || completed.reference.deref().reason!==reason)throw new Error('reobserved diamond did not deliver exactly once');
completed.reference.deref().removeEventListener('abort',completed.listener);
await collect();
if(removed.reference.deref() || completed.reference.deref())throw new Error('last observer or completed composite retained');
removed.source.abort('after removal');removed.other.abort('after removal');
if(calls!==1)throw new Error('removed callback delivered');
if(!controlledNode){
  // The supplied public limits are 8 per target and 16 shared, copied at create.
  // These registrations can all fit only after actual composite-link retirement.
  const first=new EventTarget(), second=new EventTarget(), listeners=[];
  for(let index=0;index<16;index++){
    const listener=()=>{};listeners.push(listener);
    (index<8 ? first : second).addEventListener('work',listener);
  }
  let refused;try{new EventTarget().addEventListener('work',()=>{});}catch(error){refused=error;}
  if(!(refused instanceof RangeError) || refused.code!=='ERR_QAPLET_LIMIT')throw new Error('shared copied listener limit');
  for(let index=0;index<16;index++)(index<8 ? first : second).removeEventListener('work',listeners[index]);
  const placeholder=AbortSignal.timeout(60000);placeholder.onabort=null;
  const {check}=await import('host:abort');check(1,2);
}
