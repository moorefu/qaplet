// Controlled GC and real owner delivery; no ordinary differential timing claim.
const controlledNode=typeof gc==='function';
const hold=controlledNode ? setTimeout(()=>{throw new Error('timeout observer did not deliver');},5000) : undefined;
let resolve, firstCalls=0, secondCalls=0, directCalls=0, workCalls=0;
const completed=new Promise(done=>{resolve=done;});
function setup(){
  const timed=AbortSignal.timeout(500), firstController=new AbortController();
  const left=AbortSignal.any([timed,new AbortController().signal]);
  const right=AbortSignal.any([timed,new AbortController().signal]);
  const diamond=AbortSignal.any([left,right]);
  const first=AbortSignal.any([timed,firstController.signal]);
  const owner=new EventTarget();owner.addEventListener('work',()=>{workCalls++;},{signal:timed});
  timed.addEventListener('abort',()=>{directCalls++;},{once:true});
  first.addEventListener('abort',()=>{firstCalls++;});
  diamond.addEventListener('abort',()=>{
    secondCalls++;
    if(diamond.reason.name!=='TimeoutError' || first.reason!=='unrelated winner')throw new Error('wrong cancellation reason');
    owner.dispatchEvent(new Event('work'));
    if(firstCalls!==1 || secondCalls!==1 || directCalls!==1 || workCalls!==0)throw new Error('shared timeout callback or binding order');
    resolve();
  },{once:true});
  firstController.abort('unrelated winner');
  return {reference:new WeakRef(timed),diamond,owner,first};
}
const state=setup();
for(let index=0;index<12;index++){
  if(controlledNode){await new Promise(setImmediate);gc();}else await Promise.resolve();
}
if(!state.reference.deref())throw new Error('shared diamond timeout lost its observers');
await completed;
if(controlledNode)clearTimeout(hold);
else {const {check}=await import('host:abort');check(1,1);}
