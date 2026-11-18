// Controlled engine-GC probe only; no ordinary platform-support claim.
function setup() {
  const timed=AbortSignal.timeout(60000);
  const firstController=new AbortController(), secondController=new AbortController();
  const first=AbortSignal.any([timed,firstController.signal]);
  const second=AbortSignal.any([timed,secondController.signal]);
  const listener=()=>{};
  first.addEventListener('abort',listener);
  second.addEventListener('abort',listener);
  firstController.abort('first winner');
  first.removeEventListener('abort',listener);
  return {reference:new WeakRef(timed),second,secondController};
}
const state=setup();
if(typeof gc==='function') {
  for(let index=0;index<12;index++){await new Promise(setImmediate);gc();}
} else {
  for(let index=0;index<12;index++)await Promise.resolve();
}
if(!state.reference.deref())throw new Error('timeout collected while second composite remains observed');
if(state.second.aborted)throw new Error('unrelated composite unexpectedly aborted');
state.secondController.abort('second winner');
if(typeof gc!=='function') {
  const {check}=await import('host:abort');
  check(1,1);
}
