const check=(ok,label)=>{if(!ok)throw new Error(label);};
let batch=0,jobs=0,tick=false,nested=false,timeout=false;
setImmediate(()=>{
  batch++;
  setTimeout(()=>{check(batch===40,'timeout interrupted immediate batch');timeout=true;},1);
  setImmediate(()=>{
    check(batch===40 && jobs===300 && tick,'nested immediate batch/checkpoint');nested=true;
    setTimeout(()=>check(timeout && nested && batch===40,'phase callbacks missing'),1);
  });
  process.nextTick(()=>{tick=true;});
  let chain=Promise.resolve();
  for(let i=0;i<300;i++)chain=chain.then(()=>jobs++);
  // Make the new timeout eligible without relying on an exact firing time.
  // A same-batch immediate still precedes it, regardless of elapsed time.
  const until=Date.now()+10;while(Date.now()<until){}
});
for(let i=1;i<40;i++)setImmediate(()=>{check(tick && jobs===300,'incomplete checkpoint before next immediate');batch++;});
