// Controlled engine-GC probe only; no ordinary platform support claim.
function setup(){
  const timed=AbortSignal.timeout(60000), controller=new AbortController();
  timed.addEventListener('abort',()=>{});
  const result=AbortSignal.any([timed,controller.signal]), listener=()=>{};
  result.addEventListener('abort',listener);
  controller.abort('winner');
  result.removeEventListener('abort',listener);
  return new WeakRef(timed);
}
const reference=setup();
if(typeof gc==='function'){
  for(let index=0;index<12;index++){await new Promise(setImmediate);gc();}
}else{
  for(let index=0;index<12;index++)await Promise.resolve();
}
if(!reference.deref())throw new Error('independently observed timeout collected after composite abort');
if(typeof gc!=='function'){
  const {check}=await import('host:abort');
  check(1,2);
}
